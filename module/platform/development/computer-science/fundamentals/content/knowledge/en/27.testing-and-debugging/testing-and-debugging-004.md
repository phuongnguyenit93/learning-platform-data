# Đối chiếu kết quả với đặc tả và vấn đề xác định đáp án đúng

Khi kiểm thử một chương trình, chúng ta thường chạy một đầu vào, nhận một kết quả rồi hỏi: **“Kết quả này có đúng không?”** Câu hỏi tưởng như đơn giản, nhưng câu trả lời chỉ có ý nghĩa khi biết chương trình **được yêu cầu làm gì** và có cách xác định **kết quả mong đợi**.

Ví dụ, chương trình tính phí vận chuyển trả về `30_000` đồng cho đơn hàng 499.000 đồng. Giá trị đó đúng hay sai? Nếu đặc tả quy định miễn phí vận chuyển cho đơn từ 500.000 đồng, kết quả này có vẻ đúng. Nhưng nếu đơn hàng là 500.000 đồng mà chương trình vẫn trả `30_000`, ta đã tìm thấy một sai lệch ở ranh giới. Nếu đặc tả chỉ viết “đơn hàng lớn được miễn phí vận chuyển”, ta **chưa có đủ thông tin** để biết kết quả nào đúng.

Trong kiểm thử phần mềm, khả năng đưa ra phán quyết như vậy được gọi là **test oracle** (cơ chế xác định kết quả kiểm thử). Bài học này giải thích cách chuyển đặc tả thành tiêu chí kiểm chứng, so sánh kết quả thực tế với kết quả kỳ vọng và xử lý **oracle problem**: làm thế nào kiểm thử khi khó hoặc không thể biết trước đáp án đúng tuyệt đối.

Đây là một kỹ năng nền tảng của khoa học máy tính vì nó kết nối **logic và mệnh đề**, **thuật toán**, **biểu diễn dữ liệu**, **hợp đồng giao diện**, **cơ sở dữ liệu** và **hành vi hệ thống** với hoạt động phát triển, kiểm thử và gỡ lỗi.

## 1. Thế nào là “đúng” trong kiểm thử phần mềm?

### 1.1. Đúng so với một tiêu chuẩn xác định

Trong kiểm thử, **expected result** là hành vi hoặc kết quả được chờ đợi theo một tiêu chuẩn; **actual result** là những gì hệ thống thực sự thực hiện. Kiểm thử đối chiếu hai bên và đưa ra kết luận theo tiêu chí được xác định trước.

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Đầu vào (input) | Dữ liệu và điều kiện đưa vào hệ thống | Tổng tiền đơn hàng 500.000 đồng |
| Điều kiện ban đầu (precondition) | Trạng thái cần có trước khi chạy | Đơn hàng chưa thanh toán, dữ liệu hợp lệ |
| Đặc tả (specification) | Quy tắc hệ thống phải tuân thủ | Từ 500.000 đồng được miễn phí giao hàng |
| Kết quả kỳ vọng (expected) | Đầu ra hoặc trạng thái phù hợp đặc tả | Phí vận chuyển = 0 đồng |
| Kết quả thực tế (actual) | Đầu ra, lỗi, trạng thái hay tác dụng phụ thực tế | Phí vận chuyển = 30.000 đồng |
| Tiêu chí so sánh (oracle/check) | Quy tắc quyết định phù hợp hay không | Hai giá trị phí phải bằng nhau |

Nếu kỳ vọng là 0 nhưng thực tế là 30.000, phép đối chiếu phát hiện **sự không phù hợp với đặc tả đang dùng**.

Tuy nhiên, một kiểm thử đạt **không chứng minh phần mềm đúng với mọi đầu vào**. Nó chỉ cung cấp bằng chứng rằng hệ thống đáp ứng những điều kiện đã được kiểm tra. Kiểm thử không chạy có thể bỏ sót lỗi; đặc tả sai hoặc oracle sai có thể khiến kết quả kiểm thử gây hiểu lầm.

### 1.2. Ba lớp đúng đắn cần phân biệt

- **Đúng theo yêu cầu (conformance):** hành vi phù hợp hợp đồng, quy tắc và tiêu chí chấp nhận đã công bố.
- **Đúng theo mục đích sử dụng (fitness for purpose):** phần mềm thực sự giải quyết được nhu cầu của người dùng. Yêu cầu có thể được mô tả sai, thiếu hoặc không phản ánh tình huống thực tế.
- **Đúng trong bối cảnh vận hành:** ngoài giá trị đầu ra, hệ thống còn đáp ứng ràng buộc về thời gian, tính nhất quán dữ liệu, quyền truy cập, khả năng phục hồi và những yêu cầu phi chức năng khác.

Một chức năng có thể vượt mọi bài kiểm thử dựa trên yêu cầu hiện tại nhưng vẫn gây sai sót nghiệp vụ nếu yêu cầu viết thiếu. Vì vậy, chất lượng kiểm thử phụ thuộc cả **chất lượng đặc tả**.

## 2. Đặc tả là gì và lấy từ đâu?

**Đặc tả phần mềm** mô tả hành vi hệ thống phải có trong những điều kiện xác định. Đặc tả không nhất thiết là một tài liệu dài; nó có thể xuất hiện dưới nhiều hình thức.

| Hình thức | Ví dụ | Lưu ý |
| --- | --- | --- |
| Yêu cầu bằng ngôn ngữ tự nhiên | “Đơn từ 500.000 đồng miễn phí vận chuyển” | Có thể mơ hồ, thiếu trường hợp biên |
| Bảng quyết định | Các mức đơn hàng → mức phí | Dễ kiểm tra đủ tổ hợp điều kiện |
| Hợp đồng API | HTTP status, schema JSON, quy tắc lỗi | Cần mô tả ngữ nghĩa, không chỉ kiểu |
| Tiền điều kiện/hậu điều kiện | Đầu vào hợp lệ → đầu ra không âm | Hữu ích khi lập luận hình thức |
| Bất biến (invariant) | Số dư tài khoản không âm trong phạm vi quy định | Thường cần kiểm tra qua nhiều trạng thái |
| Quy tắc nghiệp vụ | Không cho hoàn tiền vượt khoản đã thanh toán | Cần xác định trạng thái và ngoại lệ |
| Tiêu chí chấp nhận | Given–When–Then cho một luồng | Giúp liên hệ với mục đích người dùng |
| Chuẩn bên ngoài | Chuẩn giao thức, định dạng, quy định áp dụng | Phải xác định phiên bản và phạm vi áp dụng |

**Mã nguồn hiện tại không tự động là đặc tả đúng.** Nếu viết kiểm thử với kỳ vọng sao chép chính cách mã hiện tại tính toán, lỗi trong mã có thể được sao chép vào bài kiểm thử và trở thành “đáp án” sai.

### 2.1. Làm rõ các chỗ mơ hồ trước khi chọn đáp án

Đặc tả “Miễn phí giao hàng cho đơn từ 500.000 đồng” vẫn cần trả lời:

1. Tổng tiền tính **trước hay sau giảm giá**?
2. Đơn hàng đúng **500.000 đồng** có miễn phí không?
3. Đơn hàng gồm nhiều sản phẩm thì tính trên tổng nào?
4. Phí vận chuyển có phụ thuộc vùng giao hàng hoặc phương thức giao không?
5. Nếu tổng tiền âm, không phải số nguyên hoặc thiếu dữ liệu thì xử lý thế nào?
6. Đơn vị là VND hay một loại tiền tệ khác?
7. Quy tắc áp dụng ở thời điểm tạo giỏ hàng hay thời điểm chốt đơn?

Nếu chưa có câu trả lời, đừng “đoán cho hợp lý” rồi coi đoán định là yêu cầu đã được phê duyệt. Hãy ghi nhận điểm chưa rõ và thống nhất với người chịu trách nhiệm nghiệp vụ.

### 2.2. Chuyển câu tự nhiên thành một đặc tả có thể kiểm thử

Để minh họa, **giả sử** nhóm đã thống nhất quy tắc sau:

> Với tổng tiền sản phẩm sau giảm giá, trước phí vận chuyển, tính bằng số nguyên đồng Việt Nam: nếu tổng tiền nhỏ hơn 500.000 đồng thì phí vận chuyển là 30.000 đồng; nếu tổng tiền từ 500.000 đồng trở lên thì phí vận chuyển là 0 đồng. Tổng tiền không phải số nguyên an toàn hoặc âm là đầu vào không hợp lệ và phải bị từ chối.

Ta có thể biểu diễn hàm tính phí bằng biểu thức:

\[
\operatorname{fee}(s)=
\begin{cases}
\text{lỗi đầu vào}, & s\notin\mathbb{Z},\;s<0,\text{ hoặc }s\text{ ngoài miền số nguyên an toàn},\\
30{,}000, & 0\leq s<500{,}000,\\
0, & 500{,}000\leq s\leq \mathrm{MAX\_SAFE\_INTEGER}.
\end{cases}
\]

Biểu thức xác định rõ ba nhóm đầu vào và các điểm biên. Nó cung cấp cơ sở để xây dựng các trường hợp kiểm thử.

## 3. Quy trình đối chiếu expected và actual

Một bài kiểm thử thường gồm bốn hành động quen thuộc: **Arrange → Act → Assert**, đôi khi bổ sung Cleanup.

1. **Arrange (chuẩn bị):** xây dựng dữ liệu, trạng thái, thời gian và phụ thuộc cần thiết.
2. **Act (thực hiện):** gọi chức năng, API hoặc thao tác người dùng.
3. **Assert (đối chiếu):** so sánh giá trị, lỗi, trạng thái và tác dụng phụ với đặc tả.
4. **Cleanup (dọn dẹp):** giải phóng tài nguyên hoặc khôi phục trạng thái kiểm thử khi cần.

```mermaid
flowchart TD
    SPEC["Đặc tả / hợp đồng"] --> ORACLE["Xác định kết quả hoặc thuộc tính kỳ vọng"]
    INPUT["Dữ liệu và điều kiện ban đầu"] --> RUN["Thực thi hệ thống"]
    RUN --> ACTUAL["Quan sát kết quả thực tế"]
    ORACLE --> CMP{"So sánh theo tiêu chí"}
    ACTUAL --> CMP
    CMP -->|"Phù hợp"| PASS["PASS trong phạm vi kiểm tra"]
    CMP -->|"Không phù hợp"| FAIL["FAIL: điều tra sai lệch"]
    CMP -->|"Chưa thể kết luận"| UNK["INCONCLUSIVE: cần thêm bằng chứng"]
```

Trạng thái **không thể kết luận** quan trọng trong những hệ thống mà kiểm tra bị gián đoạn, môi trường không ổn định, kết quả có xác suất hoặc kỳ vọng còn mơ hồ. Không nên tự động đổi “không quan sát được kết quả” thành “đạt”.

### 3.1. Ví dụ với TypeScript và Vitest

Triển khai mẫu theo đặc tả đã thống nhất:

```ts
// shipping.ts
export function shippingFeeVnd(subtotalVnd: number): number {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new RangeError("Invalid subtotal");
  }

  return subtotalVnd >= 500_000 ? 0 : 30_000;
}
```

Kiểm thử đối chiếu từ bảng kỳ vọng độc lập với mã thực thi:

```ts
// shipping.test.ts
import { describe, expect, it } from "vitest";
import { shippingFeeVnd } from "./shipping";

describe("shippingFeeVnd", () => {
  it.each([
    { subtotal: 0, expected: 30_000 },
    { subtotal: 1, expected: 30_000 },
    { subtotal: 499_999, expected: 30_000 },
    { subtotal: 500_000, expected: 0 },
    { subtotal: 500_001, expected: 0 },
    { subtotal: 1_000_000, expected: 0 }
  ])("phí cho $subtotal là $expected", ({ subtotal, expected }) => {
    // Arrange: giá trị subtotal, expected từ đặc tả
    // Act: chạy hàm
    const actual = shippingFeeVnd(subtotal);

    // Assert: kết quả thực tế phải bằng kết quả kỳ vọng
    expect(actual).toBe(expected);
  });

  it.each([-1, 1.5, Number.NaN, Number.POSITIVE_INFINITY])(
    "từ chối subtotal không hợp lệ: %s",
    (subtotal) => {
      expect(() => shippingFeeVnd(subtotal)).toThrow(RangeError);
    }
  );
});
```

Điểm cần nhận ra: giá trị `expected` được viết từ **quy tắc nghiệp vụ**, không được tính bằng cách sao chép biểu thức điều kiện trong hàm `shippingFeeVnd`. Nhờ vậy, một lỗi như thay `>=` bằng `>` có thể bị phát hiện tại đầu vào đúng 500.000 đồng.

### 3.2. Một bài kiểm thử có thể cho kết quả “xanh” nhưng vô nghĩa

Ví dụ sau có vấn đề:

```ts
const actual = shippingFeeVnd(500_000);
const expected = shippingFeeVnd(500_000);
expect(actual).toBe(expected);
```

Hai vế gọi cùng hàm với cùng dữ liệu; nếu hàm sai một cách nhất quán thì bài kiểm thử vẫn đạt. Đây là ví dụ của **oracle không độc lập**.

Tương tự, không nên viết:

```ts
const actual = shippingFeeVnd(500_000);
expect(actual === 0 || actual === 30_000).toBe(true);
```

Nếu đặc tả yêu cầu kết quả phải bằng 0, phép kiểm tra cho phép cả 30.000 quá lỏng và không phát hiện được lỗi mà ta quan tâm.

## 4. Kỹ thuật tạo dữ liệu kiểm thử từ đặc tả

Dữ liệu kiểm thử nên được chọn có chủ đích để kiểm tra các quy tắc, không chỉ vài giá trị ngẫu nhiên.

### 4.1. Phân lớp tương đương (equivalence partitioning)

Chia miền đầu vào thành những nhóm dự kiến có cùng kiểu hành vi:

| Lớp | Điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| Không hợp lệ: âm | `s < 0` | Bị từ chối |
| Không hợp lệ: sai kiểu số | `NaN`, vô cực, số thập phân, số vượt miền an toàn | Bị từ chối |
| Hợp lệ: chưa đạt ngưỡng | `0 ≤ s < 500_000` | Phí 30.000 |
| Hợp lệ: đạt ngưỡng | `s ≥ 500_000` trong miền an toàn | Phí 0 |

Kiểm tra một hoặc một số đại diện mỗi lớp giúp bao phủ các hành vi khác nhau. Tuy nhiên, không được tự cho rằng mọi đầu vào trong cùng một lớp thực sự hoạt động như nhau: đây là một **giả thuyết thiết kế kiểm thử** cần có cơ sở từ đặc tả và mã nguồn.

### 4.2. Phân tích giá trị biên (boundary value analysis)

Nếu điều kiện sử dụng ngưỡng 500.000, hãy ưu tiên:

- `499_999`: ngay dưới ngưỡng.
- `500_000`: đúng tại ngưỡng.
- `500_001`: ngay trên ngưỡng.

Những điểm này dễ lộ lỗi `>` so với `>=`, sai một đơn vị hoặc làm tròn sai. Cũng nên xem các biên của miền hợp lệ như 0, giá trị âm, `Number.MAX_SAFE_INTEGER` và giá trị ngoài miền.

### 4.3. Bảng quyết định khi có nhiều điều kiện

Nếu công ty thêm miễn phí vận chuyển cho thành viên VIP, phép kiểm tra giờ phụ thuộc ít nhất hai yếu tố. Một bảng quyết định minh họa:

| Tổng tiền hợp lệ | VIP | Phí mong đợi |
| --- | --- | --- |
| Dưới 500.000 | Không | 30.000 |
| Dưới 500.000 | Có | 0 |
| Từ 500.000 | Không | 0 |
| Từ 500.000 | Có | 0 |

Bảng giúp phát hiện tổ hợp còn thiếu. Chỉ tạo bảng sau khi quy tắc VIP đã được xác nhận, vì đặc tả ban đầu **không quy định** về VIP.

### 4.4. Kiểm thử theo chuyển trạng thái

Với đối tượng có trạng thái, một cặp đầu vào/đầu ra thường chưa đủ. Ví dụ đơn hàng có chuỗi:

```text
DRAFT --submit--> SUBMITTED --pay--> PAID --ship--> SHIPPED
                    |
                    +--cancel--> CANCELLED
```

Cần xác định các chuyển trạng thái hợp lệ, không hợp lệ và tác dụng phụ đi kèm. Nếu đặc tả nói “đơn đã giao không thể hủy”, test oracle phải kiểm tra **trạng thái sau thao tác**, mã lỗi và dữ liệu lưu trữ chứ không chỉ nội dung thông báo trên giao diện.

## 5. Test oracle: nguồn nào quyết định kết quả đúng?

**Test oracle** là cơ chế cung cấp kỳ vọng hoặc nhận định mà ta dùng để phân loại kết quả kiểm thử. Oracle có thể là một hàm tính đáp án, một bộ quy tắc, một hệ thống tham chiếu, một bảng dữ liệu hoặc con người có chuyên môn.

| Loại oracle | Ví dụ | Ưu điểm | Rủi ro hoặc giới hạn |
| --- | --- | --- | --- |
| **Đáp án chính xác** | `2 + 3 = 5`; phí đúng bằng 0 | Dễ tự động hóa | Phải có đặc tả chính xác |
| **Quy tắc/bất biến** | Tổng tiền không âm; kết quả sắp xếp tăng dần | Không cần biết toàn bộ đầu ra | Thuộc tính có thể quá yếu |
| **Hệ thống tham chiếu** | So sánh parser mới với parser chuẩn | Bao phủ nhiều tình huống | Bản tham chiếu cũng có thể sai |
| **Phiên bản trước (regression)** | Snapshot JSON đã duyệt | Phát hiện thay đổi bất ngờ | Dễ giữ nguyên hành vi cũ vốn sai |
| **Con người đánh giá** | Chất lượng bản dịch hoặc giao diện | Xem xét được ngữ cảnh | Tốn chi phí và có tính chủ quan |
| **Thống kê/ngưỡng** | Tỉ lệ lỗi dưới mức chấp nhận | Phù hợp kết quả có biến động | Cần mẫu đủ đại diện và tiêu chí rõ |
| **Quan hệ biến đổi (metamorphic)** | Khi nhân dữ liệu đầu vào, quan hệ đầu ra phải được giữ | Dùng được khi đáp án chính xác khó tính | Chỉ kiểm tra một quan hệ, không chứng minh đúng hoàn toàn |

Oracle càng phù hợp với **rủi ro cần phát hiện**, kết luận của kiểm thử càng đáng tin. Không có oracle tốt cho mọi bài toán và mọi loại đầu vào.

### 5.1. Oracle có thể sai hoặc mâu thuẫn

Giả sử tài liệu mô tả “miễn phí từ 500.000” nhưng bảng ví dụ lại ghi 500.000 → 30.000. Hai nguồn mâu thuẫn. Không thể sửa bằng cách ưu tiên tùy tiện nguồn dễ kiểm tra hơn. Cần làm rõ với người có thẩm quyền và ghi lại quy tắc được xác nhận.

Ngay cả oracle được tự động hóa cũng là **mã phần mềm**, có thể chứa lỗi do dùng sai đơn vị, sai làm tròn, đọc nhầm đặc tả hoặc tính trên dữ liệu đã bị biến đổi.

### 5.2. Độ mạnh của oracle

Một oracle chỉ kiểm tra `actual !== undefined` yếu hơn oracle kiểm tra đúng kết quả và trạng thái. Tuy nhiên, oracle mạnh hơn thường tốn công xây dựng và dễ phụ thuộc vào chi tiết triển khai.

Ví dụ, với API tạo đơn:

- Chỉ kiểm tra HTTP 200: rất yếu.
- Kiểm tra status 201 và mã đơn hợp lệ: tốt hơn.
- Kiểm tra tổng tiền, tồn kho, trạng thái lưu, sự kiện nghiệp vụ và không có giao dịch trùng: phù hợp hơn cho một luồng quan trọng.

**Kiểm tra đúng hành vi đã cam kết**, tránh khóa kiểm thử vào những chi tiết nội bộ không cần thiết như thứ tự hàm được gọi hoặc tên biến cục bộ.

## 6. Oracle problem: khi không biết trước đáp án đúng

Trong nhiều bài toán, tính được đáp án kỳ vọng có thể **khó ngang hoặc khó hơn** việc chạy chương trình cần kiểm tra:

- Một thuật toán tối ưu tìm tuyến đường gần tốt nhất giữa rất nhiều điểm.
- Mô hình học máy trả lời một câu hỏi bằng ngôn ngữ tự nhiên.
- Hệ thống gợi ý xếp hạng hàng nghìn sản phẩm.
- Chương trình mô phỏng thời tiết hoặc các hiện tượng vật lý phức tạp.
- Hệ thống phân tán xử lý các yêu cầu đến đồng thời.
- Thuật toán xử lý ảnh, âm thanh hay dữ liệu đo lường có sai số.

Với các trường hợp này, đôi khi **không tồn tại một giá trị expected đơn giản** để ghi vào `expect(actual).toBe(expected)`. Đây là **vấn đề xác định test oracle**.

Điều đó **không có nghĩa phần mềm không thể kiểm thử**. Ta có thể kiểm tra từng phần của hành vi bằng thuộc tính, quan hệ giữa các lần chạy, hệ thống tham chiếu, mẫu dữ liệu đã được chuyên gia gán nhãn hoặc kiểm tra dựa trên hợp đồng.

### 6.1. Kiểm tra thuộc tính thay vì tính sẵn toàn bộ đáp án

Giả sử cần kiểm thử hàm `sortNumbers` với đầu vào dài hàng triệu phần tử. Ta có thể không muốn tự viết một mảng kỳ vọng khổng lồ.

Một kết quả được sắp xếp tăng dần phải thỏa mãn ít nhất:

1. Độ dài đầu ra bằng độ dài đầu vào.
2. Mỗi phần tử xuất hiện với **số lần bằng nhau** ở đầu vào và đầu ra.
3. Các phần tử kề nhau theo thứ tự không giảm.

Với miền số nguyên hữu hạn, các thuộc tính này **đủ để đặc trưng** một kết quả sắp xếp không giảm đúng; với dữ liệu có comparator tùy biến hoặc giá trị đặc biệt như `NaN`, phải xác định lại quan hệ thứ tự và ngữ nghĩa so sánh.

```ts
function isNonDecreasing(xs: readonly number[]): boolean {
  return xs.every((value, index) =>
    index === 0 || xs[index - 1] <= value
  );
}

function counts(xs: readonly number[]): Map<number, number> {
  const result = new Map<number, number>();
  for (const x of xs) {
    result.set(x, (result.get(x) ?? 0) + 1);
  }
  return result;
}

function sameMultiset(
  a: readonly number[],
  b: readonly number[]
): boolean {
  const ca = counts(a);
  const cb = counts(b);
  return ca.size === cb.size &&
    [...ca].every(([value, count]) => cb.get(value) === count);
}

function checkSortResult(
  input: readonly number[],
  output: readonly number[]
): void {
  if (
    input.length !== output.length ||
    !isNonDecreasing(output) ||
    !sameMultiset(input, output)
  ) {
    throw new Error("Sort result violates specification");
  }
}
```

Ví dụ này áp dụng cho mảng số không chứa `NaN`; để đơn giản nên dùng số nguyên an toàn. Với nhiều bản ghi có khóa trùng, còn phải xác định **stability** (thứ tự tương đối của các bản ghi bằng khóa có cần giữ nguyên hay không) nếu đặc tả yêu cầu sắp xếp ổn định.

### 6.2. Property-based testing

Thay vì chỉ chạy vài mẫu tự viết, **property-based testing** tạo nhiều đầu vào, kiểm tra cùng một thuộc tính và thường cố thu nhỏ đầu vào gây lỗi.

Ví dụ mã giả với thư viện tạo dữ liệu:

```ts
// Pseudocode: tên API minh họa, không gắn với thư viện cụ thể.
for (const input of generateIntegerArrays()) {
  const output = sortNumbers(input);
  checkSortResult(input, output);
}
```

Một thư viện property-based thật còn có tính năng tạo dữ liệu trong miền, seed để tái lập và shrinking để rút gọn trường hợp thất bại. **Sinh nhiều đầu vào không thay thế oracle**; nếu thuộc tính kiểm tra sai hoặc quá yếu, hàng nghìn lần chạy vẫn có thể bỏ sót lỗi.

### 6.3. Metamorphic testing: so sánh các lần chạy với nhau

**Metamorphic testing** kiểm tra quan hệ giữa đầu ra khi đầu vào được biến đổi theo một quy tắc đã biết. Ta có thể chưa biết đáp án cụ thể cho từng đầu vào nhưng biết quan hệ nào phải được giữ.

Ví dụ chuyển độ C sang độ F theo công thức `F(C) = 9C/5 + 32`. Nếu tăng nhiệt độ đầu vào lên 10°C thì kết quả Fahrenheit phải tăng 18°F:

\[
F(C+10)-F(C)=18.
\]

Mã kiểm thử:

```ts
import { expect, it } from "vitest";
import { celsiusToFahrenheit } from "./temperature";

it("tăng 10°C làm tăng 18°F", () => {
  const values = [-40, -10, 0, 20, 100];

  for (const c of values) {
    const delta =
      celsiusToFahrenheit(c + 10) -
      celsiusToFahrenheit(c);
    expect(delta).toBeCloseTo(18, 10);
  }
});
```

Quan hệ này giúp phát hiện một số lỗi nhưng **không đủ** để chứng minh công thức hoàn toàn đúng. Chẳng hạn `F(C) = 1.8C + 31` cũng thỏa mãn quan hệ tăng 10°C → tăng 18°F nhưng sai ở mọi giá trị đúng một độ. Vì vậy, nên kết hợp với một **điểm neo** độc lập như `F(0) = 32`.

Một quan hệ biến đổi khác cho hàm sắp xếp: hoán vị thứ tự đầu vào không được thay đổi **đa tập** kết quả, và việc sắp xếp lần thứ hai phải cho cùng kết quả nếu đầu ra đã đúng thứ tự.

### 6.4. Differential testing: so sánh các triển khai

Khi có hai hoặc nhiều triển khai độc lập của cùng một hợp đồng, ta có thể chạy cùng đầu vào và so sánh kết quả đã chuẩn hóa.

Ví dụ một bộ phân tích cú pháp JSON tự viết được đối chiếu với thư viện đáng tin cậy trên những chuỗi JSON hợp lệ. Nếu hai bộ phân tích cho kết quả khác nhau, đó là **dấu hiệu cần điều tra**.

Cần thận trọng:

- Các thư viện có thể áp dụng phiên bản chuẩn hoặc chế độ tương thích khác nhau.
- Hai triển khai có thể có lỗi giống nhau.
- Bản tham chiếu không tự động là chân lý tuyệt đối.
- Khác nhau về cách biểu diễn đối tượng, thứ tự khóa hay làm tròn không nhất thiết là lỗi nếu hợp đồng cho phép.

Việc so sánh cần dựa vào **ngữ nghĩa** được yêu cầu thay vì luôn so sánh chuỗi byte đầu ra.

### 6.5. Con người và hệ thống có tính xác suất

Với phân loại ảnh, chatbot hay hệ gợi ý, một kết quả “đúng” có thể phụ thuộc nhãn từ con người, đánh giá chuyên gia, tiêu chuẩn an toàn và thước đo thống kê.

Có thể áp dụng:

- Bộ dữ liệu đánh giá đã được gán nhãn và xem xét chất lượng.
- Nhiều người chấm độc lập khi kết quả có tính chủ quan.
- Metric như precision, recall hoặc tỉ lệ sai theo nhóm tình huống.
- Kiểm tra vi phạm các quy tắc cứng (ví dụ đầu ra không được lộ dữ liệu nhạy cảm).
- Thử nghiệm trên các kịch bản đại diện và giám sát sau triển khai.

Không nên dùng một điểm số tổng hợp để kết luận mọi phản hồi đều đúng. Đặc biệt, mô hình có thể đạt điểm trung bình cao nhưng mắc lỗi nghiêm trọng ở nhóm tình huống hiếm hoặc có tác động lớn.

## 7. So sánh đúng loại kết quả: bằng nhau có nghĩa gì?

Một phép `actual === expected` có thể đúng với số nguyên đơn giản, nhưng không đủ hoặc không phù hợp cho mọi dữ liệu.

### 7.1. Số nguyên, số thực và đơn vị đo

- Với **số lượng**, **số tiền biểu diễn bằng số nguyên** hoặc mã trạng thái, thường cần so sánh chính xác.
- Với **số thực dấu phẩy động**, các phép tính có thể phát sinh sai số làm tròn.
- Với **tiền tệ có phần thập phân**, có thể dùng số nguyên theo đơn vị nhỏ nhất hoặc thư viện thập phân phù hợp quy tắc tài chính; không tự ý đặt dung sai lớn che lỗi làm tròn tiền.

Ví dụ JavaScript:

```ts
const actual = 0.1 + 0.2;

// Có thể thất bại do cách biểu diễn số thực nhị phân:
console.assert(actual === 0.3);

// Hợp lý hơn cho phép tính dấu phẩy động thông thường:
console.assert(Math.abs(actual - 0.3) < 1e-12);
```

Một so sánh số thực thực tế thường dùng **dung sai tuyệt đối hoặc tương đối**, tùy quy mô:

\[
|a-e|\leq \max(\epsilon_\text{abs},\epsilon_\text{rel}\cdot |e|).
\]

Dung sai phải được lựa chọn từ sai số thuật toán, đơn vị đo và mức chính xác nghiệp vụ, không phải chọn tùy tiện để “cho test xanh”. Với kết quả gần 0, dung sai tuyệt đối thường cần thiết.

### 7.2. Danh sách có cần đúng thứ tự?

Giả sử API tìm kiếm trả về các mục:

```json
[
  { "id": 11, "name": "A" },
  { "id": 22, "name": "B" }
]
```

Nếu đặc tả yêu cầu sắp xếp theo điểm giảm dần, thứ tự là phần của hợp đồng. Nếu đặc tả chỉ nói trả về **tập các ID phù hợp**, so sánh mảng theo vị trí có thể báo lỗi giả. Khi đó cần chuẩn hóa và so sánh tập hoặc đa tập theo đúng yêu cầu, đồng thời phân biệt dữ liệu trùng có được chấp nhận hay không.

### 7.3. JSON, cấu trúc dữ liệu và schema

Nhiều phép đối chiếu cần:

- Kiểm tra đủ trường bắt buộc và kiểu dữ liệu.
- Kiểm tra ràng buộc miền giá trị, ví dụ `totalVnd >= 0`.
- Kiểm tra giá trị chính xác ở các trường mang ý nghĩa nghiệp vụ.
- Bỏ qua trường biến động nếu **hợp đồng cho phép**, chẳng hạn `requestId`.
- Phân biệt trường không tồn tại, giá trị `null` và chuỗi rỗng nếu API quy định khác nhau.

Không nên xóa quá nhiều trường trước khi so sánh, vì như vậy có thể bỏ qua lỗi cần phát hiện.

### 7.4. Thời gian, ngẫu nhiên và bất định

Với thời gian hiện tại hoặc mã định danh ngẫu nhiên, không nên khẳng định một giá trị cố định không thể dự đoán. Có thể:

- **Tiêm đồng hồ giả (fake clock)** vào đơn vị được kiểm thử để kiểm soát thời gian.
- Kiểm tra định dạng, độ dài, tính duy nhất trong phạm vi được yêu cầu đối với ID.
- Kiểm tra khoảng thời gian cho phép thay vì một timestamp tuyệt đối.
- Cố định seed khi cần tái lập thử nghiệm có yếu tố ngẫu nhiên.

Tuy nhiên, **dùng seed cố định không tự động chứng minh bộ sinh ngẫu nhiên an toàn cho mật mã**. Đó là vấn đề khác, cần tiêu chuẩn và phương pháp đánh giá phù hợp.

## 8. Khi kết quả bao gồm trạng thái và tác dụng phụ

Nhiều chức năng không chỉ trả về một giá trị. Ví dụ thao tác chuyển tiền có thể trả `success: true` nhưng ghi sai số dư hoặc trừ tiền hai lần. Khi đó, kết quả cần kiểm tra là **hành vi tổng thể**:

\[
\text{Kết quả quan sát}=(\text{response},\ \text{state sau},\ \text{tác dụng phụ},\ \text{lỗi},\ \text{thời gian}).
\]

### 8.1. Ví dụ chuyển tiền

Giả sử hợp đồng yêu cầu với giao dịch chuyển thành công số tiền `m` từ tài khoản A sang B:

- `balanceA_after = balanceA_before - m`.
- `balanceB_after = balanceB_before + m`.
- Tổng số dư A và B không đổi nếu không có phí và không có giao dịch khác.
- Không được tạo hai giao dịch ghi nhận cho một yêu cầu có khóa idempotency giống nhau theo hợp đồng.

Kiểm thử có thể đọc lại dữ liệu trong kho sau khi thực hiện, chứ không chỉ kiểm tra response. Cũng phải xác định rõ trạng thái khi một bước thất bại: giao dịch có được rollback nguyên tử không, có thông báo lỗi phù hợp không?

### 8.2. Hệ thống bất đồng bộ và nhất quán cuối cùng

Trong hệ thống phân tán, tác dụng phụ có thể xuất hiện sau một khoảng trễ:

```text
HTTP nhận yêu cầu → hàng đợi thông điệp → worker xử lý → cập nhật cơ sở dữ liệu
```

Kiểm tra ngay lập tức “bản ghi phải tồn tại” có thể thất bại dù hệ thống hoạt động đúng theo hợp đồng **eventual consistency**. Ngược lại, chờ vô hạn cũng không đúng.

Cần xác định:

- Điều kiện nào phải đúng **ngay khi API phản hồi**?
- Điều kiện nào được phép đúng **trong một khoảng thời gian hữu hạn**?
- Khoảng thời gian và tỷ lệ hoàn thành nào là mục tiêu được chấp nhận?
- Thao tác lặp lại hoặc trùng thông điệp phải có kết quả gì?

Ví dụ với điều kiện “đơn được đánh dấu xử lý trong tối đa 5 giây”, bài kiểm thử có thể polling theo khoảng ngắn đến khi điều kiện đúng hoặc hết hạn. Mốc 5 giây phải lấy từ yêu cầu đã thống nhất, không được tự nghĩ ra rồi xem là lỗi hệ thống.

## 9. Xử lý kết quả kiểm thử mơ hồ hoặc không ổn định

### 9.1. Phân biệt lỗi phần mềm, lỗi kiểm thử và giới hạn oracle

Giả sử kiểm thử thất bại một lần nhưng chạy lại thì đạt. Có thể do:

- Lỗi tranh chấp hoặc race condition thật trong chương trình.
- Dữ liệu kiểm thử bị dùng chung giữa các lần chạy.
- Phụ thuộc mạng hoặc dịch vụ ngoài không ổn định.
- Thời gian chờ quá ngắn so với hợp đồng.
- Oracle sai, so sánh nhầm thứ tự hoặc kỳ vọng nhầm thời gian.
- Nhiều thao tác nền làm thay đổi trạng thái ngoài dự kiến.

**Flaky test** là phép kiểm thử có kết quả không ổn định khi điều kiện kiểm tra được xem là tương đương. Không nên tự động loại bỏ kiểm thử flaky; cần xác định nguồn bất định và thiết kế khả năng tái lập.

### 9.2. Một quy trình điều tra khi expected khác actual

1. **Ghi lại bằng chứng:** đầu vào, precondition, phiên bản mã, cấu hình, seed, đồng hồ, log và kết quả thực tế.
2. **Xác minh oracle:** kỳ vọng được suy ra từ quy tắc nào; quy tắc có đủ rõ và còn hiệu lực không?
3. **Tái hiện với trường hợp nhỏ nhất:** rút gọn dữ liệu hoặc chuỗi thao tác gây sai lệch.
4. **Kiểm tra ranh giới:** số nguyên/float, múi giờ, thứ tự, trạng thái ban đầu, tính đồng thời.
5. **Khoanh vùng mã:** truy ngược từ quan sát đến nơi xử lý, dùng breakpoint hoặc log có cấu trúc khi phù hợp.
6. **Sửa đúng nguyên nhân:** sửa logic hoặc làm rõ đặc tả; nếu oracle sai thì sửa kiểm thử và ghi nhận lý do.
7. **Tăng bảo vệ hồi quy:** thêm bài kiểm thử cho tình huống vừa được phát hiện.

Đừng sửa giá trị `expected` thành `actual` chỉ để làm bài kiểm thử đạt. Việc đổi đáp án chỉ đúng khi đã xác minh rằng **đặc tả hoặc test oracle cũ không chính xác**.

### 9.3. Ba loại kết luận nên được phân biệt

| Kết luận | Khi nào dùng | Hành động tiếp theo |
| --- | --- | --- |
| **Pass** | Quan sát thỏa các điều kiện đã định | Ghi nhận phạm vi kiểm chứng |
| **Fail** | Có sai lệch rõ với đặc tả/oracle hợp lệ | Điều tra lỗi, bổ sung dữ liệu tái hiện |
| **Inconclusive/Blocked** | Không chạy được, đặc tả mâu thuẫn, thiếu bằng chứng | Sửa môi trường hoặc làm rõ yêu cầu rồi kiểm tra lại |

Các framework có thể chỉ hỗ trợ trạng thái pass/fail/skip; nhóm phát triển vẫn nên giữ rõ nguyên nhân trong báo cáo, thay vì coi test bị skip là đã xác nhận đúng.

## 10. Cách xây dựng oracle đáng tin cậy

Một quy trình có thể áp dụng trong nhiều dự án:

**Bước 1 — Xác định mục tiêu của phép kiểm tra.** Muốn xác minh công thức, hợp đồng API, bất biến dữ liệu, chính sách bảo mật hay mục tiêu hiệu năng?

**Bước 2 — Tìm nguồn đặc tả có thẩm quyền.** Đọc quy tắc nghiệp vụ, hợp đồng hệ thống hoặc tiêu chuẩn áp dụng; ghi lại phạm vi phiên bản.

**Bước 3 — Liệt kê điều kiện và trường hợp ngoại lệ.** Xác định đầu vào hợp lệ, không hợp lệ, biên, trạng thái và điều kiện môi trường.

**Bước 4 — Chọn loại oracle phù hợp.** Dùng expected chính xác khi tính được; thuộc tính/bất biến, quan hệ biến đổi hoặc tham chiếu độc lập khi không có đáp án đầy đủ.

**Bước 5 — Thiết kế phép so sánh theo ngữ nghĩa.** Số thực có dung sai phù hợp; tập và đa tập phải được so sánh đúng ý nghĩa; dữ liệu bất đồng bộ cần điều kiện thời gian.

**Bước 6 — Tách việc tính kỳ vọng khỏi mã đang kiểm thử khi có thể.** Bảng dữ liệu được duyệt, công thức độc lập và ví dụ thủ công giúp tránh lỗi chung giữa code và test.

**Bước 7 — Xem xét trường hợp test có thể “đạt nhầm”.** Thử hình dung một lỗi cụ thể (đảo dấu `>=`, bỏ một bản ghi, trả lại dữ liệu cũ) và hỏi oracle hiện tại có phát hiện được không.

**Bước 8 — Lưu bằng chứng có thể tái lập.** Kèm commit, phiên bản môi trường, input và nguyên nhân kiểm thử thất bại để hỗ trợ gỡ lỗi.

### 10.1. Kiểm thử kiểm thử bằng mutation testing

**Mutation testing** chủ động tạo các biến thể lỗi nhỏ trong mã, ví dụ đổi `>=` thành `>`, thay `+` bằng `-` hoặc xóa một điều kiện. Nếu bộ test vẫn đạt với phiên bản lỗi, có thể bộ test thiếu ca kiểm tra hoặc oracle quá yếu.

Với ví dụ tính phí vận chuyển:

```diff
- return subtotalVnd >= 500_000 ? 0 : 30_000;
+ return subtotalVnd > 500_000 ? 0 : 30_000;
```

Ca kiểm thử tại đúng `500_000` phải phát hiện khác biệt này. Mutation testing không thay thế phân tích yêu cầu: một mutation sống sót có thể tương đương về hành vi trong miền đang xét, hoặc bộ kiểm thử chưa bao phủ đường đi đó.

### 10.2. Traceability: nối yêu cầu với kiểm thử

Với hệ thống lớn, bảng truy vết cho biết yêu cầu nào được kiểm tra bởi bài nào:

| Mã yêu cầu | Đặc tả | Bài kiểm thử |
| --- | --- | --- |
| SHIP-01 | Tổng dưới 500.000 → phí 30.000 | `subtotal=499_999` |
| SHIP-02 | Tổng từ 500.000 → phí 0 | `subtotal=500_000` |
| SHIP-03 | Tổng âm hoặc sai định dạng → lỗi | `subtotal=-1`, `NaN` |
| SHIP-04 | Tiền dùng số nguyên an toàn | `subtotal=1.5`, số quá lớn |

Mã yêu cầu ở bảng chỉ là ví dụ minh họa, không phải danh sách yêu cầu của một sản phẩm có thật. Khi yêu cầu thay đổi, bảng giúp tìm test nào cần được xem xét lại.

## 11. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Sao chép chính thuật toán đang kiểm thử để tính expected | Oracle có thể mắc cùng lỗi | Dùng bảng ví dụ, công thức độc lập, quy tắc nghiệp vụ |
| Xem đầu ra hiện tại là đáp án đúng | Hợp thức hóa hành vi sai | Đối chiếu đặc tả và tiêu chí chấp nhận |
| Chỉ kiểm tra “không ném lỗi” | Bỏ qua sai giá trị, trạng thái và tác dụng phụ | Assert hành vi quan trọng |
| Không kiểm tra biên | Dễ bỏ sót lỗi dấu so sánh và làm tròn | Dùng boundary value analysis |
| So sánh float bằng tuyệt đối trong mọi trường hợp | Có thể báo lỗi do sai số biểu diễn | Dùng dung sai được thiết kế theo bài toán |
| Bỏ qua thứ tự hoặc dữ liệu trùng không đúng hợp đồng | Kết quả sai vẫn được chấp nhận | Chọn so sánh danh sách/tập/đa tập phù hợp |
| Chốt expected khi đặc tả mơ hồ | Test có thể “đúng” theo giả định cá nhân | Làm rõ yêu cầu, ghi lại quyết định |
| Dùng snapshot không được xem xét | Ghi nhớ hành vi sai như chuẩn hồi quy | Review thay đổi snapshot theo ngữ nghĩa |
| Cố định một thời gian hoặc ID ngẫu nhiên không kiểm soát | Kiểm thử không ổn định | Tiêm đồng hồ, cố định seed, kiểm tra thuộc tính |
| Giả định hệ thống bất đồng bộ cập nhật tức thì | Báo lỗi giả hoặc test flaky | Kiểm tra giới hạn thời gian theo hợp đồng |
| Chỉ kiểm tra response, không kiểm tra dữ liệu | Bỏ sót tác dụng phụ sai | Assert trạng thái, sự kiện và bản ghi khi cần |

## 12. Bài tập vận dụng

### Bài tập 1 — Viết bảng expected từ đặc tả

Đặc tả: “Khách hàng được giảm 10% trên tổng tiền sản phẩm nếu tổng tiền ít nhất 1.000.000 đồng; mức giảm làm tròn xuống đến đồng; tổng tiền âm bị từ chối.”

Hãy lập bảng expected cho tổng tiền `999_999`, `1_000_000`, `1_000_001`, `0` và `-1`. Nêu rõ expected đang là **mức giảm** hay **số tiền cần thanh toán**.

*Gợi ý:* Nếu kiểm tra **mức giảm**, các kết quả tương ứng là 0, 100.000, 100.000, 0 và lỗi đầu vào. Trường hợp 1.000.001 được giảm 100.000 đồng sau khi làm tròn xuống.

### Bài tập 2 — Nhận diện oracle yếu

Xem kiểm thử:

```ts
const actual = normalizeEmail("TEST@EXAMPLE.COM");
expect(actual.length).toBeGreaterThan(0);
```

Điều gì vẫn có thể sai dù kiểm thử đạt? Hãy đưa ra một kiểm tra mạnh hơn **sau khi xác nhận quy tắc chuẩn hóa email**.

*Gợi ý:* Kiểm tra độ dài không cho biết địa chỉ có được chuẩn hóa đúng. Không được tự giả định rằng mọi phần trước dấu `@` phải đổi thành chữ thường: quy tắc áp dụng cần được xác nhận theo sản phẩm và chuẩn giao tiếp.

### Bài tập 3 — Bài toán khó biết đáp án

Một hệ thống tìm đường đi trên đồ thị trọng số không âm. Với đồ thị rất lớn, bạn khó tính trước đường đi ngắn nhất cho từng cặp đỉnh. Hãy đề xuất ít nhất ba cách kiểm tra kết quả.

*Gợi ý:* Kiểm tra đường đi gồm các cạnh hợp lệ và bắt đầu/kết thúc đúng đỉnh; tổng trọng số được tính đúng; kiểm tra trên đồ thị nhỏ có đáp án đã biết; so sánh với thuật toán tham chiếu độc lập; kiểm tra quan hệ khi nhân đồng đều các trọng số dương với một hệ số dương. Một đường đi hợp lệ không nhất thiết là ngắn nhất.

### Bài tập 4 — Phát hiện oracle mâu thuẫn

Tài liệu yêu cầu viết “đơn từ 500.000 đồng miễn phí vận chuyển”, nhưng một bảng test mẫu lại ghi `subtotal=500_000, expected=30_000`. Là người kiểm thử, bạn sẽ xử lý thế nào trước khi cập nhật test?

*Gợi ý:* Ghi nhận mâu thuẫn, tìm người phụ trách yêu cầu, thống nhất quy tắc và sửa tài liệu/test liên quan có lý do rõ ràng. Không tùy tiện chọn một trong hai vì thuận tiện.

### Bài tập 5 — Đánh giá một API bất đồng bộ

Đặc tả nói: “Sau khi tạo đơn thành công, trạng thái xác nhận phải xuất hiện trong tối đa 3 giây.” API trả HTTP 202 ngay lập tức và worker cập nhật cơ sở dữ liệu trong nền. Vì sao một assertion chạy ngay sau HTTP 202 có thể không phù hợp? Thiết kế cách kiểm tra tốt hơn.

*Gợi ý:* Poll trạng thái với thời hạn 3 giây, xác nhận đơn đúng ID, phân biệt timeout, lỗi dữ liệu và request thất bại. Mốc 3 giây lấy trực tiếp từ đặc tả của bài tập.

## 13. Câu hỏi tự kiểm tra

1. Test oracle khác với hàm mà ta đang kiểm thử ở điểm nào?
2. Vì sao một bài kiểm thử vượt qua không chứng minh chương trình đúng với mọi đầu vào?
3. Khi đặc tả thiếu quy tắc cho một trường hợp biên, điều gì cần làm trước khi viết expected?
4. Phân lớp tương đương và phân tích giá trị biên hỗ trợ tạo test thế nào?
5. Khi không có đáp án chính xác, có thể dùng bất biến, metamorphic testing và differential testing ra sao?
6. Vì sao một thuộc tính đúng vẫn có thể không đủ mạnh để phát hiện lỗi?
7. Trong kiểm thử API bất đồng bộ, cần phân biệt kết quả nào là tức thời và kết quả nào cần chờ?
8. Khi expected khác actual, vì sao cần kiểm tra cả đặc tả và oracle trước khi quyết định sửa mã?

## 14. Tổng kết

**Kiểm thử là đối chiếu hành vi thực tế với một kỳ vọng có căn cứ.** Giá trị của kết quả kiểm thử phụ thuộc đồng thời vào ba yếu tố: đặc tả đủ rõ, phép quan sát phản ánh đúng hành vi cần kiểm tra và oracle có khả năng phân biệt đúng/sai theo tiêu chí đã chọn.

Với bài toán đơn giản, oracle có thể là một giá trị expected chính xác. Với bài toán phức tạp, kết quả bất định hoặc không thể tính trước, ta cần kết hợp thuộc tính, bất biến, quan hệ giữa các lần chạy, hệ thống tham chiếu và đánh giá chuyên môn. Không có oracle nào thay thế được việc hiểu **hợp đồng và rủi ro thực sự của phần mềm**.

Khi rèn luyện kiểm thử và gỡ lỗi, hãy luôn hỏi: **“Đáp án đúng đến từ đâu, trong điều kiện nào, và kiểm tra hiện tại có thể bỏ sót những sai lệch gì?”** Câu hỏi ấy giúp biến một phép so sánh tự động thành bằng chứng có ý nghĩa về chất lượng chương trình.

