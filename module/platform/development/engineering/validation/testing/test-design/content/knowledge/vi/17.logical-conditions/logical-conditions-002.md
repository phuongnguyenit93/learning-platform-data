# Condition coverage và decision coverage khác nhau thế nào

Một quyết định trong mã có thể được tạo từ nhiều điều kiện nhỏ. Ví dụ, hệ thống chỉ cho phép ghi danh khi tài khoản đang hoạt động **và** người học đã hoàn thành môn tiên quyết. Nếu chỉ kiểm tra kết quả cuối của quyết định, người kiểm thử có thể bỏ sót một điều kiện chưa từng nhận đủ các giá trị đúng và sai. Ngược lại, nếu chỉ kiểm tra từng điều kiện, kết quả tổng thể của quyết định cũng có thể chưa từng đi qua cả hai hướng.

**Condition coverage** tập trung vào giá trị đúng/sai của từng điều kiện nguyên tử. **Decision coverage** tập trung vào kết quả đúng/sai của toàn bộ quyết định. Hai tiêu chí liên quan nhưng đo hai điều khác nhau. Một bộ test có thể đạt condition coverage mà chưa đạt decision coverage; cũng có thể đạt decision coverage trong khi một điều kiện con chưa nhận đủ hai giá trị.

Khi thiết kế test hộp trắng, cần phân tích cả điều kiện con và quyết định tổng thể, sau đó chọn dữ liệu để kích hoạt các kết quả còn thiếu. Nếu yêu cầu cần chứng minh mỗi điều kiện độc lập làm thay đổi kết quả quyết định, có thể cần tiêu chí mạnh hơn như MC/DC. Các tỷ lệ coverage chỉ cho biết phần cấu trúc đã được thực thi; mỗi test vẫn cần oracle và khẳng định gắn với quy tắc nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích condition coverage và decision coverage bằng ngôn ngữ rõ ràng.
- Phân biệt điều kiện nguyên tử với quyết định tổng hợp.
- Tính tỷ lệ condition coverage và decision coverage từ một bộ test.
- Nhận diện tình huống đạt một tiêu chí nhưng chưa đạt tiêu chí còn lại.
- Thiết kế test để bao phủ cả hai giá trị của từng điều kiện và cả hai kết quả của quyết định.
- Phân tích ảnh hưởng của AND, OR, NOT và short-circuit.
- Phân biệt condition/decision coverage với MC/DC.
- Đọc báo cáo coverage và bổ sung test theo đúng khoảng trống.
- Liên kết điều kiện, quyết định, test case và yêu cầu nguồn.

## 1. Điều kiện nguyên tử và quyết định tổng hợp

**Điều kiện nguyên tử (atomic condition)** là một biểu thức Boolean nhỏ nhất được xem xét riêng trong một quyết định. Nó nhận một trong hai giá trị: true hoặc false.

**Quyết định (decision)** là biểu thức Boolean tổng hợp xác định luồng chương trình sẽ đi theo hướng nào. Một quyết định có thể chứa một hoặc nhiều điều kiện nguyên tử được kết hợp bằng AND, OR, NOT hoặc các toán tử logic khác.

Ví dụ, hệ thống chỉ cho phép người học ghi danh khi tài khoản hoạt động và môn tiên quyết đã hoàn thành:

~~~javascript
const isActive = user.active;
const hasPrerequisite = completedPrerequisite(user);
const canEnroll = isActive && hasPrerequisite;

if (canEnroll) {
  createEnrollment(user);
} else {
  rejectEnrollment(user);
}
~~~

Trong ví dụ:

- Điều kiện A: tài khoản đang hoạt động.
- Điều kiện B: người học đã hoàn thành môn tiên quyết.
- Quyết định D: A AND B.

Quyết định D chỉ true khi cả A và B đều true. Nếu một trong hai điều kiện false, quyết định D false.

### 1.1. Phân biệt ở cấp độ cần đo

| Tiêu chí | Đối tượng được đo | Câu hỏi cần trả lời |
|---|---|---|
| Condition coverage | Từng điều kiện nguyên tử | Mỗi điều kiện đã nhận true và false chưa? |
| Decision coverage | Kết quả của toàn bộ quyết định | Quyết định đã cho kết quả true và false chưa? |
| Condition/decision coverage | Cả hai cấp độ trên | Mỗi điều kiện có true/false và mỗi quyết định có true/false chưa? |

Condition coverage không chỉ đếm số lần một dòng if được chạy. Nó xem từng điều kiện con trong biểu thức. Decision coverage không yêu cầu mọi điều kiện con phải đổi giá trị; nó yêu cầu kết quả tổng thể của quyết định đi qua các kết quả có thể có.

Các ví dụ bảng chân trị dưới đây dùng giá trị Boolean của từng điều kiện để giải thích hai tiêu chí. Khi áp dụng vào mã có short-circuit, cần xét thêm việc toán hạng có thực sự được đánh giá hay không. Một giá trị được gán cho biến không tự động được tính là một lần đánh giá điều kiện trong mọi công cụ coverage.

### 1.2. Công thức tính

Với các điều kiện Boolean được tính trong phạm vi:

\[
\text{Condition Coverage} =
\frac{\text{Số giá trị điều kiện true/false đã được quan sát}}
{\text{Tổng số giá trị điều kiện cần quan sát}}
\times 100\%
\]

Nếu có n điều kiện nguyên tử, mỗi điều kiện cần được quan sát ở cả true và false, mẫu số là \(2n\).

Với các quyết định nhị phân:

\[
\text{Decision Coverage} =
\frac{\text{Số kết quả quyết định đã được thực thi}}
{\text{Tổng số kết quả quyết định trong phạm vi}}
\times 100\%
\]

Nếu có m quyết định nhị phân, mỗi quyết định cần có kết quả true và false, mẫu số là \(2m\). Với quyết định nhiều nhánh như switch, cần dùng định nghĩa và cách tính tương ứng của công cụ.

Hai tỷ lệ có mẫu số khác nhau và không thể thay thế cho nhau. Không cộng hoặc lấy trung bình chúng để tạo một tỷ lệ chung nếu không có quy tắc đo được xác định.

## 2. Condition coverage kiểm tra điều gì?

Condition coverage yêu cầu mỗi điều kiện nguyên tử trong một quyết định nhận cả hai giá trị true và false ít nhất một lần trong bộ test.

Ví dụ với A AND B:

| Test | A: Tài khoản hoạt động | B: Đủ môn tiên quyết | D = A AND B |
|---|---|---|---|
| TC-01 | true | false | false |
| TC-02 | false | true | false |

Xét từng điều kiện:

- A nhận true ở TC-01 và false ở TC-02.
- B nhận false ở TC-01 và true ở TC-02.

Vì vậy, cả hai điều kiện đều được quan sát ở true và false. Condition coverage đạt 100%.

Tuy nhiên, quyết định D chỉ có kết quả false ở cả hai test. Chưa có test nào làm D true. Decision coverage mới đạt 1/2, tức 50%.

### 2.1. Vì sao condition coverage chưa bảo đảm decision coverage?

Một điều kiện có thể thay đổi giá trị nhưng kết quả tổng thể vẫn giữ nguyên do điều kiện khác hoặc toán tử logic che lấp tác động của nó.

Với A AND B:

- A=true, B=false → D=false.
- A=false, B=true → D=false.

Hai điều kiện đã đổi giá trị, nhưng vì mỗi tổ hợp đều có ít nhất một điều kiện false, quyết định không bao giờ true. Nếu chỉ nhìn condition coverage, người kiểm thử có thể tưởng rằng biểu thức đã được kiểm tra đầy đủ dù nhánh cho phép chưa chạy.

Đây là lý do cần theo dõi riêng kết quả của quyết định tổng thể.

## 3. Decision coverage kiểm tra điều gì?

Decision coverage yêu cầu mỗi quyết định được thực thi với tất cả kết quả có thể có. Với một quyết định Boolean trong if/else, cần ít nhất một lần kết quả true và một lần kết quả false.

Ví dụ vẫn dùng D = A AND B:

| Test | A: Tài khoản hoạt động | B: Đủ môn tiên quyết | D = A AND B |
|---|---|---|---|
| TC-03 | true | true | true |
| TC-04 | false | true | false |

Quyết định D đã nhận true và false, do đó decision coverage đạt 100%.

Nhưng:

- A nhận true và false.
- B chỉ nhận true, chưa từng nhận false.

Condition coverage mới đạt 3/4 giá trị cần quan sát, tức 75%. Decision coverage không chứng minh từng điều kiện con đã được kiểm tra đủ hai giá trị.

### 3.1. Vì sao decision coverage chưa bảo đảm condition coverage?

Một quyết định có thể đi qua cả nhánh đúng và sai nhờ thay đổi một điều kiện, trong khi các điều kiện khác luôn giữ nguyên một giá trị.

Trong ví dụ trên, B luôn true. Quyết định đổi kết quả chỉ vì A thay đổi. Nếu có lỗi trong cách đánh giá B khi B=false, bộ test này sẽ không phát hiện được.

Do đó, decision coverage hữu ích để kiểm tra luồng tổng thể, còn condition coverage giúp kiểm tra từng yếu tố cấu thành quyết định.

## 4. So sánh trực tiếp bằng cùng một biểu thức

Dùng quyết định:

\[
D = A \land B
\]

Trong đó A là trạng thái tài khoản và B là điều kiện tiên quyết.

### 4.1. Bộ test chỉ đạt condition coverage

Ví dụ này giả định A và B được đánh giá độc lập trước khi kết hợp, hoặc ngôn ngữ/cách viết biểu thức đánh giá cả hai điều kiện. Với biểu thức short-circuit A AND B, TC-CC-02 có A=false nên B có thể không được đánh giá; khi đó công cụ instrument có thể không ghi nhận B=true và bộ test không đạt condition coverage theo cách đo thực tế.

| Test | A | B | D |
|---|---|---|---|
| TC-CC-01 | true | false | false |
| TC-CC-02 | false | true | false |

Kết quả:

| Tiêu chí | Kết quả | Lý do |
|---|---:|---|
| Condition coverage | 100% | A và B đều nhận true và false |
| Decision coverage | 50% | D chỉ nhận false |

### 4.2. Bộ test chỉ đạt decision coverage

Ví dụ này cũng cần đọc theo ngữ nghĩa đánh giá thực tế. Với short-circuit A AND B, khi A=false thì B không được đánh giá ở TC-DC-02; B vẫn chỉ được quan sát ở true, nên kết luận condition coverage 75% không thay đổi.

| Test | A | B | D |
|---|---|---|---|
| TC-DC-01 | true | true | true |
| TC-DC-02 | false | true | false |

Kết quả:

| Tiêu chí | Kết quả | Lý do |
|---|---:|---|
| Condition coverage | 75% | A đủ true/false, B chỉ true |
| Decision coverage | 100% | D nhận cả true và false |

### 4.3. Bộ test đạt cả hai tiêu chí

| Test | A | B | D |
|---|---|---|---|
| TC-CD-01 | true | true | true |
| TC-CD-02 | true | false | false |
| TC-CD-03 | false | true | false |

Kết quả:

| Tiêu chí | Kết quả | Lý do |
|---|---:|---|
| Condition coverage | 100% | A và B đều nhận true và false |
| Decision coverage | 100% | D nhận cả true và false |

Với ví dụ này, ba test là đủ để đạt cả hai tiêu chí. Không nên suy ra mọi quyết định nhiều điều kiện đều cần đúng ba test; số lượng phụ thuộc biểu thức, cách đánh giá và các ràng buộc dữ liệu.

## 5. Bảng chân trị và cách chọn dữ liệu

Bảng chân trị giúp xác định kết quả quyết định cho các tổ hợp điều kiện:

| A | B | A AND B | A OR B |
|---|---|---|---|
| false | false | false | false |
| false | true | false | true |
| true | false | false | true |
| true | true | true | true |

Từ bảng này, người thiết kế có thể:

1. Xác định mọi điều kiện nguyên tử.
2. Ghi kết quả tổng thể cho từng tổ hợp.
3. Đánh dấu giá trị true/false đã được bao phủ của từng điều kiện.
4. Đánh dấu kết quả true/false đã được bao phủ của từng quyết định.
5. Bổ sung test cho những giá trị hoặc kết quả còn thiếu.

Không nhất thiết phải thử mọi dòng của bảng chân trị để đạt condition coverage và decision coverage. Tuy nhiên, nếu có tương tác phức tạp, nhiều điều kiện hoặc rủi ro cao, cần dùng thêm tiêu chí như MC/DC hoặc bảng quyết định để chọn test có cơ sở.

## 6. Condition/decision coverage kết hợp hai yêu cầu

**Condition/decision coverage** yêu cầu đồng thời:

- Mỗi điều kiện nguyên tử được quan sát ở cả true và false.
- Mỗi quyết định tổng thể được thực thi với cả true và false.

Đây là cách kết hợp hai góc nhìn để tránh khoảng trống của từng tiêu chí riêng lẻ. Với biểu thức A AND B ở ví dụ trên, bộ ba TC-CD-01, TC-CD-02 và TC-CD-03 đáp ứng cả hai.

Condition/decision coverage vẫn chưa chứng minh mỗi điều kiện độc lập làm thay đổi kết quả quyết định. Một điều kiện có thể được quan sát ở cả hai giá trị nhưng ảnh hưởng của nó vẫn bị điều kiện khác che khuất trong các test đã chọn.

Khi cần chứng minh tính độc lập của từng điều kiện, cân nhắc MC/DC.

## 7. MC/DC khác condition/decision coverage thế nào?

**Modified Condition/Decision Coverage (MC/DC)** yêu cầu mỗi điều kiện nguyên tử phải được chứng minh có khả năng độc lập làm thay đổi kết quả của quyết định. Để chứng minh ảnh hưởng của một điều kiện, cần có một cặp test trong đó:

- Giá trị của điều kiện đang xét thay đổi.
- Các điều kiện còn lại được giữ cố định theo quy tắc MC/DC áp dụng.
- Kết quả quyết định tổng thể thay đổi.

Với D = A AND B, các cặp có thể dùng:

- TC-01 (A=true, B=true, D=true) và TC-03 (A=false, B=true, D=false) chứng minh A độc lập làm đổi D.
- TC-01 (A=true, B=true, D=true) và TC-02 (A=true, B=false, D=false) chứng minh B độc lập làm đổi D.

Ba test đó cũng đạt condition/decision coverage. MC/DC đòi hỏi thêm bằng chứng về quan hệ nhân quả độc lập giữa từng điều kiện và kết quả quyết định.

Với biểu thức phức tạp, short-circuit, masking hoặc điều kiện phụ thuộc nhau, cần áp dụng đúng biến thể MC/DC và quy tắc của tiêu chuẩn dự án. Không kết luận đạt MC/DC chỉ vì mỗi điều kiện đã có true/false.

## 8. Ảnh hưởng của AND, OR và NOT

Toán tử logic quyết định cách giá trị của điều kiện con ảnh hưởng đến kết quả tổng thể.

### 8.1. AND

Với A AND B, quyết định chỉ true khi cả hai điều kiện true. Nếu một điều kiện false, kết quả tổng thể false.

Điều này có thể khiến condition coverage đạt nhưng quyết định chỉ có kết quả false, như bộ test TC-CC-01 và TC-CC-02.

### 8.2. OR

Với A OR B, quyết định true khi ít nhất một điều kiện true. Nếu cả hai đều false, kết quả mới false.

Ví dụ:

Giả sử A và B đều được đánh giá độc lập trước khi kết hợp, như trong bảng chân trị ở phần 4.1:

| Test | A | B | A OR B |
|---|---|---|---|
| TC-OR-01 | true | false | true |
| TC-OR-02 | false | true | true |

Hai điều kiện đều nhận true và false, nhưng quyết định chỉ true. Condition coverage đạt 100%; decision coverage mới đạt 50%.

### 8.3. NOT

Với NOT A, kết quả quyết định đảo ngược giá trị của A. Một điều kiện nguyên tử và một quyết định có thể được bao phủ cùng lúc bởi hai test:

| Test | A | NOT A |
|---|---|---|
| TC-NOT-01 | true | false |
| TC-NOT-02 | false | true |

Với biểu thức nhiều điều kiện có NOT lồng nhau, cần viết lại điều kiện dưới dạng rõ ràng trước khi chọn dữ liệu để tránh nhầm dấu phủ định.

## 9. Short-circuit và điều kiện không được đánh giá

Nhiều ngôn ngữ sử dụng đánh giá ngắn mạch (short-circuit):

- Với A AND B, nếu A false thì B có thể không được đánh giá.
- Với A OR B, nếu A true thì B có thể không được đánh giá.

Ví dụ:

~~~javascript
if (user.active && hasPrerequisite(user)) {
  allowEnrollment();
}
~~~

Nếu user.active là false, hàm hasPrerequisite có thể không được gọi. Giá trị dữ liệu dự kiến của điều kiện B không đồng nghĩa với việc điều kiện B đã thực sự được đánh giá trong lần chạy đó.

Khi thiết kế test:

- Kiểm tra báo cáo coverage cho biết điều kiện nào thực sự được đánh giá.
- Tạo test khiến điều kiện đứng sau được thực thi bằng cách cho điều kiện trước có giá trị phù hợp.
- Tránh dùng hàm điều kiện có tác dụng phụ nếu thứ tự đánh giá có thể làm thay đổi trạng thái.
- Nếu cần quan sát riêng các điều kiện, có thể tính chúng trước thành các biến Boolean rồi kết hợp trong quyết định, miễn là cách viết vẫn phản ánh đúng logic và không làm thay đổi ngữ nghĩa chương trình.

Ví dụ tính trước:

~~~javascript
const active = user.active;
const prerequisiteMet = hasPrerequisite(user);
const canEnroll = active && prerequisiteMet;
~~~

Cách này làm rõ từng kết quả điều kiện trong ví dụ. Với mã thực tế, không tự tái cấu trúc chỉ để làm đẹp báo cáo coverage; mọi thay đổi mã cần có lý do và được xem xét theo quy trình phát triển.

Với biểu thức short-circuit đơn giản A AND B, muốn công cụ quan sát B ở cả true và false thì A phải true để B được đánh giá. Hai test đó lần lượt làm quyết định true và false; cần thêm một test A=false để bao phủ giá trị false của A. Vì vậy, trong trường hợp cụ thể này, condition coverage theo số lần đánh giá có thể kéo theo decision coverage. Các ví dụ condition-only ở phần trước minh họa sự khác biệt về mặt giá trị logic khi điều kiện được đánh giá độc lập; chúng không thay thế việc kiểm tra ngữ nghĩa short-circuit của mã thật.

## 10. Quy trình thiết kế test từ condition và decision coverage

Có thể áp dụng quy trình sau:

1. **Chọn phạm vi mã và yêu cầu.** Xác định hàm hoặc quyết định cần kiểm tra và quy tắc nghiệp vụ liên quan.
2. **Liệt kê các quyết định.** Đánh dấu if, while, for, switch, toán tử điều kiện và các điểm phân nhánh.
3. **Tách điều kiện nguyên tử.** Viết từng điều kiện Boolean riêng và định nghĩa giá trị true/false trong nghiệp vụ.
4. **Lập bảng chân trị.** Tính kết quả tổng thể của từng tổ hợp có thể.
5. **Đánh dấu condition coverage.** Ghi mỗi điều kiện đã nhận true và false chưa.
6. **Đánh dấu decision coverage.** Ghi mỗi quyết định đã trả về true và false chưa.
7. **Chọn test tối thiểu có ý nghĩa.** Dùng dữ liệu thực tế để kích hoạt các giá trị và kết quả còn thiếu.
8. **Xem xét short-circuit.** Xác minh điều kiện có thực sự được đánh giá hay bị bỏ qua.
9. **Bổ sung MC/DC nếu cần.** Chọn các cặp test chứng minh ảnh hưởng độc lập của từng điều kiện.
10. **Viết oracle.** Kiểm tra kết quả nghiệp vụ, trạng thái và tác dụng phụ chứ không chỉ số coverage.
11. **Chạy và đọc báo cáo.** Xác nhận các điều kiện và quyết định được công cụ ghi nhận đúng.
12. **Truy vết và lưu bằng chứng.** Liên kết test với yêu cầu, vị trí mã và kết quả thực thi.

## 11. Ví dụ thực tế: quyết định cho phép ghi danh

Giả sử nền tảng học trực tuyến chỉ cho phép ghi danh nếu:

- Tài khoản đang hoạt động.
- Người dùng có vai trò Người học.
- Đăng ký khóa học đang mở.

Biểu thức logic:

\[
D = A \land B \land C
\]

Trong đó:

- A: tài khoản hoạt động.
- B: vai trò là Người học.
- C: đăng ký đang mở.

### 11.1. Bộ test đề xuất

| Test | A: Tài khoản hoạt động | B: Vai trò người học | C: Đăng ký mở | D | Kết quả mong đợi |
|---|---|---|---|---|---|
| TC-ENR-01 | true | true | true | true | Cho phép tiếp tục kiểm tra điều kiện khác |
| TC-ENR-02 | false | true | true | false | Từ chối do tài khoản không hoạt động |
| TC-ENR-03 | true | false | true | false | Từ chối do sai vai trò |
| TC-ENR-04 | true | true | false | false | Từ chối do đăng ký đã đóng |

Bộ test này giúp mỗi điều kiện có true và false, đồng thời quyết định có true và false. Nếu thứ tự kiểm tra trong mã là tuần tự và có return sớm, dữ liệu ở TC-ENR-03 và TC-ENR-04 cần giữ các điều kiện trước đó ở true để thực sự đi tới điều kiện đang xét.

### 11.2. Kiểm tra tác dụng phụ

Nếu quyết định D false, hệ thống có thể trả về một lý do từ chối cụ thể. Ngoài phản hồi, cần kiểm tra:

- Không tạo ghi danh hoạt động.
- Không giữ chỗ.
- Không tạo yêu cầu thanh toán.
- Không cấp quyền truy cập khóa học.
- Ghi audit nếu chính sách yêu cầu.

Nếu D true, test này mới chứng minh đủ điều kiện qua quyết định đang xét. Nó chưa chứng minh người học đã đủ điều kiện tiên quyết, khóa học còn chỗ hoặc thanh toán thành công nếu các điều kiện đó nằm ở quyết định khác.

## 12. Đọc báo cáo coverage và xử lý khoảng trống

Khi báo cáo chỉ ra một điều kiện chưa được bao phủ:

1. Xác định điều kiện nguyên tử và giá trị còn thiếu.
2. Kiểm tra có dữ liệu hợp lệ nào kích hoạt giá trị đó không.
3. Xác định điều kiện trước đó có làm short-circuit hoặc ngăn nhánh tới được không.
4. Bổ sung test với các điều kiện còn lại được thiết lập phù hợp.
5. Chạy lại và kiểm tra giá trị điều kiện được công cụ ghi nhận.

Khi báo cáo chỉ ra quyết định chưa được bao phủ:

1. Xác định kết quả true hoặc false còn thiếu.
2. Lập bảng chân trị để tìm tổ hợp tạo ra kết quả đó.
3. Kiểm tra tổ hợp có thể xảy ra theo nghiệp vụ không.
4. Thiết lập dữ liệu và trạng thái để đi qua nhánh.
5. Xác minh cả kết quả trả về và tác dụng phụ tương ứng.

Không loại nhánh hoặc điều kiện khỏi báo cáo chỉ vì chưa biết cách tạo dữ liệu. Nếu tổ hợp thực sự không thể xảy ra, cần có căn cứ từ bất biến hoặc đặc tả và ghi lại quyết định loại trừ.

## 13. Những giới hạn cần hiểu

Condition coverage và decision coverage là tiêu chí cấu trúc, không phải thước đo đầy đủ chất lượng kiểm thử.

Chúng không tự bảo đảm:

- Mọi tổ hợp của nhiều điều kiện đã được kiểm tra.
- Mọi điều kiện độc lập làm thay đổi quyết định.
- Giá trị biên và dữ liệu sai định dạng đã được kiểm tra.
- Mọi đường đi, số lần lặp và trạng thái đã được bao phủ.
- Tác dụng phụ và tích hợp với hệ thống ngoài đúng.
- Kết quả nghiệp vụ đúng nếu assertion sai hoặc thiếu.

Vì vậy, cần kết hợp chúng với MC/DC khi cần chứng minh ảnh hưởng độc lập, phân lớp tương đương, giá trị biên, bảng quyết định, kiểm thử chuyển trạng thái và kiểm thử theo rủi ro.

## 14. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng condition coverage 100% đồng nghĩa decision coverage 100% | Có thể chưa chạy một kết quả tổng thể | Theo dõi riêng true/false của quyết định |
| Cho rằng decision coverage 100% đồng nghĩa condition coverage 100% | Một điều kiện con có thể luôn giữ một giá trị | Theo dõi true/false của từng điều kiện |
| Nhầm condition coverage với MC/DC | Chưa chứng minh từng điều kiện độc lập làm đổi quyết định | Dùng cặp test MC/DC theo quy tắc áp dụng |
| Không tách biểu thức thành điều kiện nguyên tử | Khó biết giá trị nào chưa được kiểm tra | Liệt kê A, B, C và định nghĩa rõ |
| Bỏ qua short-circuit | Điều kiện không thực sự được đánh giá | Kiểm tra instrument và tạo dữ liệu để đi đến điều kiện |
| Chỉ nhìn phần trăm tổng | Che khuất quyết định hoặc điều kiện cụ thể còn thiếu | Đọc báo cáo theo từng điểm quyết định |
| Chỉ assert kết quả Boolean | Không phát hiện tác dụng phụ sai | Kiểm tra trạng thái và hành động phải vắng mặt |
| Tạo tổ hợp không thể xảy ra mà không ghi lý do | Test khó tái tạo hoặc oracle không có căn cứ | Dựa trên ràng buộc và đặc tả đã xác nhận |

## 15. Checklist thiết kế condition và decision coverage

- [ ] Phạm vi hàm và yêu cầu liên quan đã được xác định.
- [ ] Mọi quyết định trong phạm vi đã được liệt kê.
- [ ] Mỗi quyết định đã được tách thành các điều kiện nguyên tử.
- [ ] Ý nghĩa nghiệp vụ của true và false đã rõ.
- [ ] Mỗi điều kiện đã được kiểm tra ở cả true và false.
- [ ] Mỗi quyết định nhị phân đã được kiểm tra ở cả true và false.
- [ ] Đã xác định condition coverage và decision coverage riêng.
- [ ] Đã xem xét AND, OR, NOT và điều kiện lồng nhau.
- [ ] Đã kiểm tra ảnh hưởng của short-circuit.
- [ ] Đã xem xét MC/DC nếu cần chứng minh ảnh hưởng độc lập.
- [ ] Mỗi test có oracle và assertion nghiệp vụ rõ.
- [ ] Tác dụng phụ phải có và phải vắng mặt được xác minh.
- [ ] Các tổ hợp không thể xảy ra có căn cứ và được ghi nhận.
- [ ] Báo cáo coverage được kiểm tra sau khi chạy.
- [ ] Test case truy vết được đến yêu cầu và vị trí mã.

## Kết luận

Condition coverage đo việc từng điều kiện nguyên tử đã nhận cả true và false; decision coverage đo việc toàn bộ quyết định đã cho ra các kết quả true và false. Một tiêu chí không thay thế tiêu chí còn lại: condition coverage có thể đạt trong khi quyết định chỉ trả về một kết quả, và decision coverage có thể đạt khi một điều kiện con chưa từng nhận đủ hai giá trị. Kết hợp cả hai giúp kiểm tra cấu trúc logic tốt hơn; MC/DC bổ sung bằng chứng mỗi điều kiện độc lập có thể làm thay đổi quyết định. Khi thiết kế test, hãy tách rõ điều kiện, lập bảng chân trị, tính riêng hai loại coverage và xác minh kết quả nghiệp vụ cùng tác dụng phụ.
