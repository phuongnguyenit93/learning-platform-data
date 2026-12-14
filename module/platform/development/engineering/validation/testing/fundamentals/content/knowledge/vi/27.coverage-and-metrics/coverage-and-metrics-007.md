# Mutation testing như một cách tìm hiểu sức phát hiện lỗi của phép kiểm thử

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích mutation testing và lý do một bộ test có thể đạt code coverage cao nhưng vẫn bỏ sót lỗi; (2) phân biệt mutant, mutation operator, killed, survived, equivalent, invalid và no-coverage; (3) tính mutation score và giải thích đúng mẫu số, các trường hợp loại trừ; (4) đọc một mutant sống sót để xác định thiếu test, assertion yếu, đường đi chưa được thực thi hay khác biệt ngoài contract; (5) thiết kế test phân biệt implementation đúng với một thay đổi nhỏ có chủ đích; (6) áp dụng mutation testing theo rủi ro và phạm vi thay đổi; (7) tránh chạy mutation testing trên suite không ổn định hoặc diễn giải sai kết quả; và (8) lập kế hoạch cải thiện test dựa trên bằng chứng từ mutant.

Bài thuộc chương **Độ bao phủ và số liệu** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một câu hỏi mà tỷ lệ dòng lệnh được chạy chưa trả lời được: **các phép kiểm thử có thực sự phát hiện được những thay đổi nhỏ nhưng có thể làm sai hành vi của chương trình hay không?**

## 1. Vì sao code coverage chưa đủ?

Code coverage cho biết test đã thực thi phần nào của chương trình theo một tiêu chí đo nhất định. Ví dụ:
- Line coverage: dòng lệnh nào đã được chạy.
- Statement coverage: câu lệnh nào đã được thực thi.
- Branch coverage: nhánh quyết định nào đã được đi qua.
- Condition coverage: các điều kiện con đã nhận giá trị true/false ra sao.

Các chỉ số này hữu ích để tìm vùng code chưa được thực thi. Tuy nhiên, việc chạy qua một dòng lệnh không đồng nghĩa test có thể nhận ra dòng đó đang tính sai.

Ví dụ:

~~~ts
function shippingFee(orderTotal: number): number {
  if (orderTotal >= 500_000) {
    return 0;
  }
  return 30_000;
}
~~~

Một test chỉ gọi hàm với orderTotal bằng 600.000 sẽ:
- thực thi điều kiện;
- đi qua nhánh miễn phí;
- nhận kết quả 0;
- có thể làm line và branch coverage của hàm trông đầy đủ.

Nhưng test đó chưa chứng minh điều kiện biên 500.000 được xử lý đúng. Nếu code bị đổi từ lớn hơn hoặc bằng thành lớn hơn, test 600.000 vẫn pass. Defect ở ranh giới không bị phát hiện.

**Mutation testing** giúp đánh giá sức phát hiện lỗi của test bằng cách tạo các thay đổi nhỏ, có chủ đích trong code rồi chạy bộ test để xem test có phát hiện được các thay đổi đó không.

### 1.1. Câu hỏi mà mutation testing trả lời

Mutation testing không chỉ hỏi “test đã chạy qua code chưa?” mà hỏi:

- Nếu một phép so sánh bị đổi, test có fail không?
- Nếu toán tử cộng bị đổi thành trừ, test có phát hiện không?
- Nếu điều kiện bị đảo, test có nhận ra hành vi sai không?
- Nếu một giá trị trả về bị thay đổi, assertion có đủ mạnh không?
- Nếu một lời gọi quan trọng bị bỏ, test có kiểm tra side effect không?

Khi test vẫn pass trước một thay đổi có ý nghĩa, bộ test có thể đang thiếu trường hợp kiểm thử hoặc assertion chưa đủ sức phân biệt.

### 1.2. Mutation testing là phép thử cho chính bộ test

Trong mutation testing:
- chương trình gốc là baseline;
- một mutant là phiên bản có một thay đổi nhỏ được tạo tự động hoặc có kiểm soát;
- test suite được chạy trên mutant;
- kết quả cho biết suite có phát hiện thay đổi đó hay không.

Mutation testing không chứng minh mọi defect thực tế đều sẽ bị phát hiện. Nó cung cấp một tập tình huống lỗi đại diện để đánh giá và cải thiện khả năng phát hiện của test.

## 2. Mutant và mutation operator

### 2.1. Mutant là gì?

**Mutant** là phiên bản của chương trình được tạo bằng cách thay đổi một phần code theo một quy tắc mutation cụ thể.

Ví dụ code gốc:

~~~ts
if (balance >= amount) {
  return "approved";
}
return "declined";
~~~

Mutant thay toán tử:

~~~ts
if (balance > amount) {
  return "approved";
}
return "declined";
~~~

Khác biệt chỉ nằm ở điều kiện biên. Với balance lớn hơn amount, hai phiên bản cho cùng kết quả. Với balance bằng amount, chúng khác nhau.

Mutant đại diện cho một lỗi giả định có thể xảy ra trong quá trình lập trình, review hoặc refactor. Nó không nhất thiết là một lỗi từng xuất hiện trong production.

### 2.2. Mutation operator là gì?

**Mutation operator** là quy tắc tạo thay đổi. Các công cụ mutation thường cung cấp nhiều operator theo ngôn ngữ và framework.

| Nhóm operator | Thay đổi minh họa | Loại lỗi có thể mô phỏng |
|---|---|---|
| Relational operator | >= thành >, < thành <= | Sai ranh giới |
| Arithmetic operator | + thành -, * thành / | Sai công thức |
| Logical operator | && thành \|\|, đảo điều kiện | Sai logic kết hợp |
| Boolean literal | true thành false | Sai cờ hoặc nhánh |
| Return value | 0 thành 1, true thành false | Sai kết quả |
| Conditional removal | Bỏ một điều kiện | Thiếu quy tắc kiểm tra |
| Unary operator | Thêm/bỏ dấu âm hoặc phủ định | Sai dấu, sai predicate |
| Collection boundary | Thay đổi index hoặc giới hạn vòng lặp | Bỏ sót/thêm phần tử |
| Method call | Bỏ hoặc thay lời gọi | Thiếu side effect |
| String/constant | Thay hằng số hoặc chuỗi | Sai mã, thông điệp hoặc cấu hình |

Danh sách operator thực tế phụ thuộc công cụ. Một operator hợp lệ trong một ngôn ngữ có thể không áp dụng được cho ngôn ngữ khác.

### 2.3. First-order và higher-order mutant

- **First-order mutant:** mỗi mutant chỉ có một thay đổi mutation.
- **Higher-order mutant:** một mutant chứa nhiều thay đổi cùng lúc.

First-order mutant thường dễ phân tích hơn vì nhóm có thể liên hệ một thay đổi với kết quả test. Higher-order mutant có thể mô phỏng tương tác giữa nhiều lỗi nhưng khó diễn giải hơn, nên thường là chủ đề nâng cao.

Trong thực hành nền tảng, nên bắt đầu bằng first-order mutation.

## 3. Kết quả của một mutant

Khi test suite chạy trên mutant, công cụ có thể phân loại kết quả. Cần hiểu đúng từng trạng thái.

### 3.1. Killed mutant

Một mutant được xem là **killed** khi ít nhất một test phát hiện được thay đổi và thất bại theo cách phù hợp.

Ví dụ:
- code gốc trả phí 0 tại ngưỡng 500.000;
- mutant đổi điều kiện >= thành >;
- test với orderTotal = 500.000 mong đợi 0;
- mutant trả 30.000;
- assertion fail.

Test đã phân biệt được behavior gốc và mutant. Đây là bằng chứng tích cực về sức phát hiện lỗi của suite đối với thay đổi đó.

Một failure chỉ do test setup hỏng hoặc môi trường không chạy được không nên tự động xem là mutant đã bị kill. Cần xác nhận failure có liên quan đến thay đổi mutant.

### 3.2. Survived mutant

Một mutant **survived** khi test suite chạy nhưng tất cả test liên quan vẫn pass, nên thay đổi không bị phát hiện.

Điều này là tín hiệu để điều tra:
- thiếu test case;
- thiếu giá trị biên;
- assertion quá yếu;
- test chỉ kiểm một phần output;
- side effect không được kiểm;
- mutant nằm trên đường đi không được thực thi;
- khác biệt chỉ xuất hiện ngoài miền input hợp lệ.

Survived không tự động có nghĩa test suite kém. Mutant có thể tương đương hoặc không có ý nghĩa theo contract. Phải phân tích trước khi kết luận.

### 3.3. Equivalent mutant

**Equivalent mutant** là mutant không làm thay đổi hành vi quan sát được trong miền input và điều kiện thuộc phạm vi contract.

Ví dụ hệ thống quy định orderTotal luôn là số không âm. Mutant thêm điều kiện orderTotal < 0 vào nhánh mà dữ liệu hợp lệ không thể đạt tới. Nếu miền input được bảo đảm đúng như vậy, thay đổi có thể tương đương đối với contract.

Equivalent mutant gây khó khăn vì không có test hợp lệ nào có thể phân biệt nó với code gốc. Việc chứng minh tương đương tổng quát có thể rất khó; thường cần phân tích miền dữ liệu và semantics.

Không nên gọi một mutant là equivalent chỉ vì chưa nghĩ ra test để kill nó. Cần ghi rationale dựa trên contract hoặc bất biến đã xác nhận.

### 3.4. Invalid hoặc uncompilable mutant

Một số mutation có thể tạo code:
- không biên dịch;
- sai kiểu;
- không hợp cú pháp;
- không thể khởi chạy.

Đây thường là mutant không hợp lệ và cần báo riêng theo quy ước của công cụ. Không nên coi mọi lỗi compile là test đã phát hiện lỗi runtime.

### 3.5. No-coverage mutant

No-coverage nghĩa là không có test nào thực thi được vị trí code bị mutation trong lần chạy được đo.

Đây là tín hiệu về reachability/coverage:
- test chưa đi vào vùng code;
- điều kiện tiền đề chưa được tạo;
- test selection bỏ qua module;
- cấu hình chạy test không đầy đủ.

No-coverage không giống survived có execution: một trường hợp chưa chạy tới code và một trường hợp đã chạy nhưng không phát hiện khác biệt cần cách điều tra khác nhau.

### 3.6. Timeout và runtime error

Công cụ có thể báo timeout hoặc lỗi runtime. Cách phân loại phụ thuộc công cụ và ngữ cảnh:
- timeout do mutant làm chương trình lặp vô hạn có thể là bằng chứng mutation được phát hiện;
- timeout do CI quá tải không phải bằng chứng đáng tin;
- exception do test setup hoặc môi trường không sẵn sàng cần phân loại riêng.

Luôn xem log và baseline. Không gộp mọi trạng thái bất thường thành killed.

## 4. Mutation score và cách tính

**Mutation score** là chỉ số mô tả tỷ lệ mutant hợp lệ, không tương đương được test suite phát hiện.

Một công thức thường dùng:

\[
Mutation\ Score =
\frac{Killed\ Mutants}
{Valid\ Mutants - Equivalent\ Mutants}
\times 100\%
\]

Trong đó:
- Killed Mutants: số mutant bị test phát hiện;
- Valid Mutants: mutant được tạo hợp lệ và thuộc phạm vi đánh giá;
- Equivalent Mutants: mutant được xác nhận tương đương theo contract.

Cách công cụ xử lý no-coverage, timeout, runtime error và mutant invalid có thể khác nhau. Vì vậy, khi báo cáo phải nêu quy ước và số lượng từng nhóm; không chỉ ghi một phần trăm.

### 4.1. Ví dụ tính mutation score

Giả sử công cụ tạo 12 mutant:

| Trạng thái | Số lượng |
|---|---:|
| Killed | 6 |
| Survived và có execution | 2 |
| No coverage | 1 |
| Equivalent đã xác nhận | 2 |
| Invalid/uncompilable | 1 |
| Tổng | 12 |

Nếu quy ước đánh giá tính cả mutant hợp lệ không được thực thi như chưa bị kill:
- Valid mutants = 6 + 2 + 1 + 2 = 11;
- Equivalent mutants = 2;
- Mẫu số = 11 - 2 = 9;
- Killed = 6.

\[
Mutation\ Score = \frac{6}{9}\times100\% \approx 66.7\%
\]

Báo cáo cũng cần nêu:
- 2 mutant survived có execution;
- 1 mutant no coverage;
- 2 equivalent;
- 1 invalid.

Nếu công cụ loại no-coverage khỏi mẫu số, score sẽ khác. Không được so sánh hai score nếu cách phân loại và mẫu số khác nhau.

### 4.2. Mutation score không phải phần trăm defect được phát hiện

Mutation score 80% không có nghĩa hệ thống sẽ phát hiện 80% mọi defect thực tế. Các mutant chỉ đại diện cho một tập thay đổi theo operator và code được chọn.

Score phụ thuộc:
- loại operator;
- vị trí mutation;
- miền input;
- test suite;
- cách xử lý equivalent/no-coverage;
- độ ổn định của môi trường;
- chất lượng oracle.

Hãy xem score như một tín hiệu để phân tích, không phải chứng nhận chất lượng tuyệt đối.

## 5. Ví dụ thực tế: mutation ở ranh giới tính phí giao hàng

### 5.1. Quy tắc nghiệp vụ

Một cửa hàng có quy tắc:
- đơn hàng từ 500.000 VND trở lên được miễn phí giao hàng;
- đơn hàng thấp hơn ngưỡng phải trả 30.000 VND;
- tổng tiền đầu vào không âm.

Implementation:

~~~ts
function shippingFee(orderTotal: number): number {
  if (orderTotal >= 500_000) {
    return 0;
  }
  return 30_000;
}
~~~

### 5.2. Bộ test ban đầu chưa đủ

~~~ts
describe("shippingFee", () => {
  it("waives fee for a large order", () => {
    expect(shippingFee(600_000)).toBe(0);
  });
});
~~~

Test thực thi cả điều kiện và nhánh miễn phí. Tuy nhiên, nó không kiểm ranh giới 500.000.

Mutation operator đổi >= thành >:

~~~ts
function shippingFee(orderTotal: number): number {
  if (orderTotal > 500_000) {
    return 0;
  }
  return 30_000;
}
~~~

Test với 600.000 vẫn pass. Mutant survived. Bộ test chưa phân biệt được hai quy tắc.

### 5.3. Thêm test biên để kill mutant

~~~ts
describe("shippingFee", () => {
  it("charges fee below the threshold", () => {
    expect(shippingFee(499_999)).toBe(30_000);
  });

  it("waives fee at the threshold", () => {
    expect(shippingFee(500_000)).toBe(0);
  });

  it("waives fee above the threshold", () => {
    expect(shippingFee(500_001)).toBe(0);
  });
});
~~~

Test tại 500.000 sẽ fail trên mutant vì mutant trả 30.000. Mutant bị killed.

### 5.4. Mỗi test bảo vệ một phần của quy tắc

| Input | Kết quả đúng | Mutant >= thành > | Test có thể phát hiện |
|---:|---:|---:|---|
| 499.999 | 30.000 | 30.000 | Không phân biệt hai phiên bản |
| 500.000 | 0 | 30.000 | Có, mutant bị kill |
| 500.001 | 0 | 0 | Không phân biệt hai phiên bản |

Ví dụ này cho thấy một test có thể chạy qua nhánh nhưng vẫn bỏ sót defect ở ranh giới. Mutation testing giúp chỉ ra đúng khoảng trống đó.

## 6. Ví dụ: mutation trong logic kết hợp điều kiện

Giả sử chỉ thành viên đang hoạt động và đơn hàng đạt ngưỡng mới được giảm giá:

~~~ts
function isEligible(activeMember: boolean, orderTotal: number): boolean {
  return activeMember && orderTotal >= 200_000;
}
~~~

Một mutation operator có thể đổi AND thành OR:

~~~ts
function isEligible(activeMember: boolean, orderTotal: number): boolean {
  return activeMember || orderTotal >= 200_000;
}
~~~

Nếu test chỉ dùng activeMember = true và orderTotal = 300.000, cả hai phiên bản đều trả true. Mutant sống sót.

Để phân biệt:
- activeMember = false, orderTotal = 300.000: code gốc false, mutant true;
- activeMember = true, orderTotal = 100.000: code gốc false, mutant true;
- activeMember = true, orderTotal = 300.000: cả hai true;
- activeMember = false, orderTotal = 100.000: cả hai false.

Hai trường hợp kết hợp một điều kiện đúng và điều kiện còn lại sai giúp phát hiện việc thay AND bằng OR.

### 6.1. Decision table

| Thành viên hoạt động | Đơn đạt ngưỡng | Kết quả đúng |
|---|---|---|
| false | false | false |
| false | true | false |
| true | false | false |
| true | true | true |

Decision table vừa giúp thiết kế test theo logic, vừa giúp hiểu vì sao mutant sống sót.

## 7. Mutation testing khác code coverage như thế nào?

Hai kỹ thuật bổ sung nhau nhưng đo hai điều khác nhau.

| Khía cạnh | Code coverage | Mutation testing |
|---|---|---|
| Câu hỏi | Test đã thực thi code nào? | Test có phát hiện thay đổi có ý nghĩa trong code không? |
| Đơn vị đo | Dòng, statement, branch, condition | Mutant được tạo theo operator |
| Kết quả | Tỷ lệ code được thực thi | Tỷ lệ mutant bị kill theo quy ước |
| Điểm mạnh | Tìm vùng chưa được chạy | Tìm test có execution nhưng assertion chưa đủ mạnh |
| Giới hạn | Không đo trực tiếp sức phát hiện lỗi | Phụ thuộc operator và có chi phí chạy cao |
| Cách dùng | Mở rộng reachability | Cải thiện oracle, boundary và assertion |

Một test suite có thể:
- coverage cao, mutation score thấp: nhiều code được chạy nhưng output không được kiểm đủ;
- coverage thấp, mutation score cao trên phần được chọn: các vùng được kiểm tốt nhưng nhiều code chưa được thực thi;
- cả hai cao: tín hiệu tốt hơn, nhưng vẫn cần xem rủi ro, test basis và các loại lỗi không được mutation mô phỏng.

Không nên dùng một chỉ số để thay thế chỉ số còn lại.

## 8. Đọc mutant sống sót để cải thiện test

Survived mutant là điểm bắt đầu điều tra. Mỗi mutant cần được xem trong ngữ cảnh contract, input domain và test hiện có.

### 8.1. Thiếu test case

Ví dụ:
- chưa có test tại ngưỡng;
- không kiểm số âm hoặc giá trị lớn nhất;
- thiếu nhánh lỗi;
- chưa kiểm input rỗng;
- thiếu trường hợp hai điều kiện xung đột.

Hành động:
- xác định input phân biệt code gốc và mutant;
- bổ sung test có expected độc lập;
- chạy lại mutant và test suite.

### 8.2. Assertion quá yếu

Ví dụ:
- chỉ kiểm HTTP 200;
- chỉ kiểm object tồn tại;
- chỉ kiểm list không rỗng;
- chỉ kiểm status chung;
- không kiểm số tiền, state hoặc side effect.

Hành động:
- kiểm giá trị cụ thể theo contract;
- kiểm invariant;
- kiểm số lượng và nội dung record;
- kiểm event hoặc side effect cần có/không được có;
- xác minh không có dữ liệu trùng.

### 8.3. Test chưa thực thi vùng bị mutation

Nếu mutant no-coverage:
- kiểm test selection;
- kiểm điều kiện tiền đề;
- xác minh module hoặc branch có nằm trong suite;
- bổ sung fixture để đi vào đường code;
- không vội sửa assertion vì test chưa chạy tới code.

### 8.4. Mutant tương đương hoặc ngoài miền hợp lệ

Nếu thay đổi không thể quan sát trong miền contract:
- ghi input domain;
- trích invariant hoặc validation bảo đảm miền;
- xác minh không có side effect khác;
- giải thích vì sao mutant tương đương;
- đánh dấu theo quy trình của công cụ.

Nếu mutant chỉ tương đương vì test data hiện tại không tạo ra trường hợp phân biệt, nó không phải equivalent. Đó có thể là test gap.

### 8.5. Test fail vì lý do không liên quan

Một mutant có thể làm test fail do:
- setup exception;
- timeout môi trường;
- test order;
- dữ liệu không hợp lệ;
- assertion ở test khác;
- mutation làm code không compile.

Cần xác nhận test nào kill mutant và failure có liên hệ nhân quả với mutation. Không nên tính một failure ngẫu nhiên là bằng chứng tốt.

## 9. Quy trình thực hiện mutation testing

Một quy trình thực tế có thể gồm:

1. **Chọn phạm vi:** module, function, package hoặc phần code mới thay đổi.
2. **Xác nhận baseline:** test suite gốc phải pass ổn định.
3. **Chọn operator:** phù hợp ngôn ngữ, code và rủi ro.
4. **Sinh mutant:** mỗi mutant có vị trí, operator và ID.
5. **Chọn test liên quan:** ưu tiên test có thể thực thi vùng mutation.
6. **Chạy test:** giữ log, thời gian, kết quả và trạng thái mutant.
7. **Phân loại:** killed, survived, equivalent, no coverage, invalid, timeout hoặc infrastructure error.
8. **Phân tích survivor:** tìm test gap, oracle gap hoặc mutant không có ý nghĩa.
9. **Cải thiện test:** thêm case/assertion hoặc sửa test design.
10. **Chạy lại:** xác nhận mutant quan trọng bị kill và test gốc vẫn pass.
11. **Báo cáo:** score, mẫu số, equivalent, no coverage, runtime và các rủi ro còn lại.

### 9.1. Baseline phải ổn định

Nếu test suite gốc đã flaky, mutation results khó tin:
- một test ngẫu nhiên fail có thể kill mutant giả;
- retry có thể che một failure thật;
- môi trường chậm có thể tạo timeout;
- kết quả giữa các lần chạy khó so sánh.

Trước khi mutation testing, cần:
- chạy baseline;
- xác minh test độc lập và ổn định;
- giữ cấu hình và seed;
- phân loại failure hiện có;
- đảm bảo test không phụ thuộc dữ liệu dùng chung.

### 9.2. Chọn test liên quan để giảm thời gian

Chạy toàn bộ suite trên từng mutant có thể rất tốn thời gian. Công cụ có thể dùng coverage map để chỉ chạy test có khả năng thực thi vùng bị mutation.

Tuy nhiên:
- test selection phải đủ chính xác;
- integration behavior có thể phụ thuộc nhiều module;
- cần một số lần chạy full suite để kiểm tra tính đầy đủ;
- không được bỏ qua test quan trọng chỉ vì dependency analysis không nhận diện được.

### 9.3. Chạy song song và cô lập

Mutation testing có thể sinh nhiều mutant độc lập. Chạy song song giúp giảm thời gian nhưng cần:
- workspace hoặc process isolation;
- test data riêng;
- không sửa cùng binary/source trong lúc worker khác chạy;
- giới hạn CPU/memory;
- thu kết quả theo mutant ID;
- xử lý timeout riêng.

Nếu test suite có shared state, chạy song song có thể làm mutation score không ổn định.

## 10. Mutation testing theo rủi ro và tầng kiểm thử

Không nhất thiết chạy mutation testing trên mọi dòng code và mọi commit. Chi phí có thể cao, nên cần chọn phạm vi theo rủi ro.

### 10.1. Ưu tiên code quan trọng

Ví dụ:
- tính phí, thuế, discount;
- authorization và access control;
- transaction và idempotency;
- state transition;
- validation dữ liệu;
- retry và error handling;
- quy tắc phân quyền;
- logic xử lý dữ liệu nhạy cảm.

Một mutant ở logic thanh toán có thể quan trọng hơn nhiều mutant ở mã format ít ảnh hưởng.

### 10.2. Ưu tiên code thay đổi

Khi pull request thay đổi một module:
- chạy mutation trên module hoặc vùng thay đổi;
- tập trung vào các dòng điều kiện và phép tính mới;
- xem test liên quan có đủ mạnh;
- mở rộng sang dependency nếu logic xuyên boundary;
- chạy full suite ở mốc phù hợp.

Cách làm incremental giúp nhóm nhận feedback nhanh hơn và tránh chi phí toàn repository cho mỗi thay đổi nhỏ.

### 10.3. Mutation testing ở các tầng

| Tầng | Mục tiêu | Lưu ý |
|---|---|---|
| Unit/domain | Kiểm sức phát hiện lỗi logic | Thường nhanh và dễ phân tích |
| Component/API | Kiểm behavior qua interface | Cần dữ liệu và dependency ổn định |
| Integration | Kiểm adapter, transaction và side effect | Mutant có thể làm test chạy lâu hơn |
| UI/system | Kiểm hành vi xuyên hệ thống | Chi phí cao, nên chọn lọc |
| Security-critical | Kiểm logic authorization/validation | Cần operator và test basis phù hợp |

Mutation testing thường dễ áp dụng nhất ở unit/domain layer, nhưng không bị giới hạn ở đó. Chọn tầng dựa trên mục tiêu và khả năng diễn giải kết quả.

## 11. Mutation testing không giống fault injection hoặc chaos engineering

Các kỹ thuật này đều tạo tình huống bất thường để quan sát hệ thống nhưng thay đổi ở những lớp khác nhau.

| Kỹ thuật | Thay đổi hoặc tác động | Mục tiêu |
|---|---|---|
| Mutation testing | Sửa code có chủ đích bằng mutation operator | Đánh giá sức phát hiện của test suite |
| Fault injection | Tạo lỗi ở dependency hoặc runtime | Kiểm xử lý lỗi và recovery |
| Chaos engineering | Tạo gián đoạn có kiểm soát trong hệ thống đang vận hành | Kiểm resilience ở điều kiện thực tế |
| Fuzz testing | Sinh input đa dạng hoặc bất thường | Tìm crash, parser bug và behavior không mong đợi |
| Property-based testing | Sinh nhiều input để kiểm invariant/property | Tìm trường hợp vi phạm thuộc tính tổng quát |

Ví dụ:
- đổi >= thành > là mutation testing;
- làm HTTP dependency timeout là fault injection;
- ngắt một node trong môi trường thử nghiệm để quan sát recovery là chaos experiment;
- sinh chuỗi ngẫu nhiên để kiểm parser là fuzz testing.

Các kỹ thuật có thể bổ sung nhau nhưng không thay thế nhau.

## 12. Hạn chế và rủi ro khi diễn giải mutation score

### 12.1. Operator không đại diện mọi loại defect

Mutation operator thường mô phỏng thay đổi nhỏ. Chúng có thể không đại diện tốt cho:
- lỗi kiến trúc;
- sai requirement;
- lỗi cấu hình;
- race condition phân tán;
- sai schema giữa service;
- lỗi bảo mật do trust boundary;
- lỗi dữ liệu do migration;
- lỗi vận hành.

Mutation score cao không chứng minh hệ thống không có các defect này.

### 12.2. Equivalent mutant làm score khó diễn giải

Equivalent mutant không thể bị kill bởi test hợp lệ trong miền contract. Việc phân loại cần chuyên môn và có thể tốn thời gian.

Không nên:
- tự động loại mọi survivor khỏi mẫu số;
- đánh dấu equivalent chỉ vì khó viết test;
- chỉnh code sản phẩm chỉ để kill một mutant không có ý nghĩa;
- so sánh score giữa nhóm có quy tắc equivalent khác nhau.

### 12.3. Test có thể kill mutant nhưng vẫn không tốt

Test có thể kill mutant vì:
- assertion kiểm implementation detail;
- snapshot thay đổi không có ý nghĩa;
- test fail do exception phụ;
- expected bị copy từ code;
- test phụ thuộc thứ tự hoặc môi trường.

Mutation score chỉ có ý nghĩa khi test ổn định và failure thực sự phản ánh behavior cần kiểm.

### 12.4. Score cao có thể khuyến khích tối ưu sai

Nếu nhóm đặt mục tiêu 100%:
- có thể viết test vô nghĩa chỉ để kill mutant;
- dành quá nhiều thời gian cho mutant tương đương;
- tăng coupling vào implementation;
- bỏ qua rủi ro chưa được operator mô phỏng;
- tạo nhiều assertion không có giá trị nghiệp vụ.

Mục tiêu là tăng chất lượng bằng chứng trên vùng rủi ro quan trọng, không chạy theo một con số tuyệt đối.

### 12.5. Chi phí chạy và bảo trì

Mutation testing có thể:
- tạo hàng trăm hoặc hàng nghìn phiên bản;
- chạy test lặp nhiều lần;
- tiêu thụ CPU/memory;
- tăng thời gian CI;
- cần phân tích equivalent;
- tạo báo cáo lớn.

Cần chọn phạm vi, test selection, parallelism và lịch chạy phù hợp. Có thể chạy trên pull request cho code quan trọng, nightly cho phạm vi rộng hơn và trước release cho vùng rủi ro cao.

## 13. Cách đặt mục tiêu và báo cáo mutation testing

Một báo cáo có ý nghĩa nên ghi:

| Trường | Nội dung |
|---|---|
| Scope | Module/package/file được mutation |
| Commit/build | Phiên bản code gốc |
| Tool/operator set | Công cụ và loại mutation |
| Total generated | Tổng mutant sinh ra |
| Invalid | Mutant không compile hoặc không hợp lệ |
| Killed | Mutant được test phát hiện |
| Survived | Mutant chạy nhưng test pass |
| No coverage | Không có test thực thi vị trí mutation |
| Equivalent | Mutant được xác nhận tương đương |
| Timeout/error | Trạng thái cần phân loại riêng |
| Mutation score | Công thức và mẫu số cụ thể |
| Runtime | Thời gian và tài nguyên |
| Findings | Test gap, assertion gap, oracle gap |
| Actions | Test bổ sung, owner và trạng thái |

### 13.1. Không chỉ báo một con số

Ví dụ báo cáo tốt:

- Scope: PricingPolicy.
- Mutant hợp lệ: 40.
- Killed: 30.
- Survived có execution: 5.
- No coverage: 2.
- Equivalent đã xác nhận: 3.
- Mutation score theo quy ước tính no-coverage là chưa kill: 30/37 = 81,1%.
- Các survivor chính: thiếu test boundary cho mức giảm giá, chưa kiểm nhánh null và thiếu assertion cho side effect ghi audit.
- Hành động: bổ sung test tại ngưỡng, kiểm null contract và xác minh audit event.

Con số này cho phép reviewer hiểu cả score lẫn phần còn thiếu.

### 13.2. Đặt ngưỡng theo baseline và rủi ro

Không có một ngưỡng mutation score phù hợp cho mọi dự án. Có thể:
- đo baseline cho module;
- đặt mục tiêu cải thiện theo kỳ;
- yêu cầu không giảm score đáng kể ở code quan trọng nếu operator set và cách tính giữ nguyên;
- tập trung vào survivor có rủi ro cao;
- không block release chỉ vì một equivalent mutant chưa phân loại nếu không có rủi ro thực tế, nhưng phải ghi rõ.

Nếu thay tool, operator set hoặc quy ước denominator, cần ghi nhận vì score không còn so sánh trực tiếp.

## 14. Ví dụ xuyên suốt: kiểm thử logic áp dụng coupon

### 14.1. Requirement

Một coupon:
- chỉ áp dụng cho thành viên active;
- đơn hàng phải từ 200.000 VND;
- mức giảm là 10%;
- mức giảm tối đa 50.000 VND;
- nếu không đủ điều kiện, discount bằng 0.

Implementation minh họa:

~~~ts
type Customer = { activeMember: boolean };

function couponDiscount(
  customer: Customer,
  orderTotal: number
): number {
  if (customer.activeMember && orderTotal >= 200_000) {
    return Math.min(orderTotal * 0.1, 50_000);
  }
  return 0;
}
~~~

### 14.2. Bộ test ban đầu

~~~ts
expect(couponDiscount({ activeMember: true }, 300_000)).toBe(30_000);
expect(couponDiscount({ activeMember: false }, 300_000)).toBe(0);
~~~

Hai test kiểm một số nhánh nhưng chưa kiểm:
- đúng ngưỡng 200.000;
- ngay dưới ngưỡng;
- mức giảm chạm trần 50.000;
- giá trị trên trần;
- thành viên active nhưng order không đủ;
- các kết hợp điều kiện.

### 14.3. Mutant có thể được sinh

| Mutation | Hành vi thay đổi | Test có thể phát hiện |
|---|---|---|
| >= thành > | Đổi điều kiện tại ngưỡng | Test orderTotal = 200.000 |
| && thành \|\| | Chỉ một điều kiện cũng được áp dụng | Test member false/order đủ và member true/order thiếu |
| 0.1 thành 0.01 | Giảm sai tỷ lệ | Test kiểm giá trị discount |
| Math.min thành Math.max | Không giới hạn mức giảm | Test order lớn vượt trần |
| 50.000 thành 5.000 | Sai giới hạn | Test tại và trên trần |
| return 0 thành return 1 | Không đủ điều kiện vẫn có discount | Test các trường hợp không đủ |

### 14.4. Bộ test được cải thiện

~~~ts
describe("couponDiscount", () => {
  it("rejects an inactive member", () => {
    expect(couponDiscount({ activeMember: false }, 300_000)).toBe(0);
  });

  it("rejects an order below the threshold", () => {
    expect(couponDiscount({ activeMember: true }, 199_999)).toBe(0);
  });

  it("applies discount at the threshold", () => {
    expect(couponDiscount({ activeMember: true }, 200_000)).toBe(20_000);
  });

  it("calculates ten percent", () => {
    expect(couponDiscount({ activeMember: true }, 300_000)).toBe(30_000);
  });

  it("caps the discount", () => {
    expect(couponDiscount({ activeMember: true }, 1_000_000)).toBe(50_000);
  });
});
~~~

Trong hệ thống tiền tệ thực tế, cần xác định kiểu số, currency và rounding rule. Ví dụ dùng number chỉ để minh họa mutation; production có thể dùng integer minor units hoặc decimal theo contract.

### 14.5. Đọc kết quả sau khi thêm test

Sau khi chạy mutation testing:
- mutant >= thành > bị kill bởi test tại ngưỡng;
- mutant && thành || bị kill bởi các test tách riêng hai điều kiện;
- mutant tỷ lệ 0.1 thành 0.01 bị kill bởi test tính discount;
- mutant bỏ cap bị kill bởi test đơn hàng lớn;
- mutant no-coverage cần xem test selection hoặc code path;
- mutant equivalent phải được phân tích theo input domain.

Bộ test tốt hơn vì các test mới có expected rõ và bảo vệ rule cụ thể, không phải chỉ vì mutation score tăng.

## 15. Bài thực hành: đánh giá sức phát hiện lỗi của một hàm phân quyền

### Bối cảnh

Một API cho phép người dùng đọc hồ sơ khi:
- người dùng đã đăng nhập;
- người dùng là chủ hồ sơ hoặc có role ADMIN;
- hồ sơ đang tồn tại.

Implementation minh họa:

~~~ts
type Principal = {
  authenticated: boolean;
  userId: string;
  roles: string[];
};

type Profile = {
  id: string;
  ownerId: string;
};

function canReadProfile(
  principal: Principal,
  profile: Profile | null
): boolean {
  if (!principal.authenticated || profile === null) {
    return false;
  }

  return principal.userId === profile.ownerId ||
    principal.roles.includes("ADMIN");
}
~~~

### 15.1. Nhiệm vụ

1. Liệt kê các mutation operator có thể áp dụng.
2. Dự đoán mutant nào có thể sống sót nếu chỉ test user là owner.
3. Thiết kế test cho user không phải owner nhưng có ADMIN.
4. Thiết kế test cho user không phải owner và không có ADMIN.
5. Thiết kế test cho unauthenticated principal.
6. Thiết kế test khi profile không tồn tại.
7. Tính mutation score với kết quả giả định:
   - 8 mutant hợp lệ;
   - 5 killed;
   - 1 survived;
   - 1 no coverage;
   - 1 equivalent đã được xác nhận.
8. Nêu cách báo cáo no-coverage và equivalent.

### 15.2. Gợi ý đáp án

Các mutation có thể gồm:
- OR thành AND;
- đảo authenticated;
- bỏ kiểm tra profile null;
- đảo phép so sánh owner;
- đổi role ADMIN thành role khác;
- trả true thay false.

Nếu chỉ test owner đã đăng nhập:
- mutant bỏ kiểm tra role ADMIN có thể sống sót;
- mutant OR thành AND có thể vẫn sống sót tùy test;
- mutant bỏ null guard chưa được kiểm;
- test không chứng minh từ chối người dùng khác.

Các trường hợp nên có:
- owner + authenticated + profile tồn tại → true;
- non-owner + ADMIN + authenticated → true;
- non-owner + non-admin + authenticated → false;
- unauthenticated owner → false;
- authenticated + profile null → false.

Theo quy ước ví dụ tính no-coverage là chưa kill:
- valid mutants = 8;
- equivalent = 1;
- denominator = 7;
- killed = 5;
- mutation score = 5/7 ≈ 71,4%.

Báo riêng 1 survived có execution và 1 no-coverage. Equivalent cần có rationale về miền input/contract. Không được gộp no-coverage vào equivalent.

### Câu hỏi tự kiểm tra

1. Mutation testing đánh giá điều gì?
2. Mutant và mutation operator khác nhau như thế nào?
3. Killed mutant có ý nghĩa gì?
4. Vì sao survived mutant cần được phân tích?
5. Equivalent mutant khác no-coverage ra sao?
6. Vì sao mutant compile error không nên tự động tính là killed?
7. Mutation score có công thức nào và vì sao phải ghi mẫu số?
8. Code coverage cao có thể đi cùng mutation score thấp như thế nào?
9. Vì sao test baseline phải ổn định?
10. Khi nào nên chạy mutation testing trên code thay đổi?
11. Vì sao không nên theo đuổi 100% mutation score bằng mọi giá?
12. Mutation testing khác fault injection ra sao?
13. Test có thể kill mutant vì lý do không liên quan không?
14. Vì sao cần phân tích input domain khi đánh giá equivalent?
15. Báo cáo mutation testing cần có gì ngoài score?

**Định hướng trả lời:** (1) Sức phát hiện của test trước các thay đổi nhỏ đại diện cho lỗi. (2) Mutant là phiên bản code đã đổi; operator là quy tắc tạo đổi. (3) Ít nhất một test phát hiện khác biệt có ý nghĩa. (4) Có thể thiếu test, assertion yếu hoặc mutant tương đương/ngoài contract. (5) Equivalent không làm đổi behavior trong miền contract; no-coverage là code chưa được test thực thi. (6) Vì code không chạy được nên test chưa chứng minh phát hiện behavior. (7) Killed chia cho valid non-equivalent mutants; cách xử lý no-coverage phải công bố. (8) Test chạy qua dòng nhưng không kiểm output đủ mạnh. (9) Tránh flaky failure làm sai phân loại mutant. (10) Khi thay đổi code quan trọng và cần feedback nhanh. (11) Vì equivalent mutant, chi phí và test gắn implementation có thể làm score cao nhưng chất lượng thấp. (12) Mutation đổi source code; fault injection tạo lỗi ở dependency/runtime. (13) Có, nếu setup hoặc môi trường fail ngoài mutation. (14) Tương đương chỉ có ý nghĩa tương đối với contract và miền input. (15) Scope, tool/operators, counts từng loại, denominator, runtime, survivors và hành động.

## 16. Checklist áp dụng mutation testing

**Chuẩn bị**
- [ ] Test suite gốc pass ổn định?
- [ ] Test basis và miền input đã rõ?
- [ ] Phạm vi mutation theo rủi ro được chọn?
- [ ] Operator set và phiên bản công cụ được ghi?
- [ ] Baseline build/commit được cố định?
- [ ] Test data và môi trường có thể tái lập?

**Thực thi**
- [ ] Mutant có ID và vị trí rõ?
- [ ] Test selection đủ để thực thi vùng mutation?
- [ ] Kết quả từng mutant được lưu?
- [ ] Killed chỉ được ghi khi test fail do mutation?
- [ ] Timeout/runtime/infrastructure errors được phân loại riêng?
- [ ] Test execution có isolation khi chạy song song?

**Phân tích**
- [ ] Survived mutant được xem xét theo contract?
- [ ] No-coverage được phân biệt với survived có execution?
- [ ] Equivalent có rationale và người xác nhận?
- [ ] Invalid mutant được báo riêng?
- [ ] Assertion/test case được cải thiện dựa trên gap thực?
- [ ] Không sửa production chỉ để kill mutant vô nghĩa?

**Báo cáo và cải thiện**
- [ ] Mutation score có công thức và mẫu số?
- [ ] Số lượng killed, survived, equivalent, no-coverage và invalid được báo?
- [ ] Score được so sánh trên cùng operator set và quy ước?
- [ ] Runtime và chi phí được ghi?
- [ ] Survivor quan trọng có owner và hành động?
- [ ] Kết quả được xem cùng coverage, risk và defect history?

---

**Ghi nhớ:** Code coverage cho biết test đã chạy qua đâu; mutation testing giúp xem test có phát hiện được thay đổi nhỏ có ý nghĩa ở những vùng đó hay không. Hãy hiểu rõ mutant, operator, killed, survived, equivalent và no-coverage trước khi tính mutation score. Một survivor có thể chỉ ra test gap hoặc assertion yếu, nhưng cũng có thể tương đương hay nằm ngoài miền contract; cần phân tích thay vì cố kill bằng mọi giá. Giữ baseline ổn định, chọn phạm vi theo rủi ro, báo rõ mẫu số và từng loại mutant, rồi dùng kết quả để cải thiện test có expected độc lập. **Mutation score là tín hiệu về sức phát hiện của bộ test đối với tập mutation đã chọn, không phải chứng nhận rằng phần mềm không còn defect.**
