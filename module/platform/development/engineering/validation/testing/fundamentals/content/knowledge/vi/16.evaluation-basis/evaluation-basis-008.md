# Tránh sao chép chính thuật toán đang kiểm thử để tạo kết quả mong đợi

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích vai trò của test oracle và expected result trong việc đánh giá một ca kiểm thử; (2) nhận diện rủi ro khi test dùng chính hàm, thuật toán, thư viện hoặc công thức của sản phẩm để tính kết quả mong đợi; (3) giải thích hiện tượng common-mode failure khi code và test cùng mắc một lỗi; (4) lựa chọn nguồn expected độc lập từ đặc tả, quy tắc nghiệp vụ, dữ liệu chuẩn, ví dụ được phê duyệt, invariant hoặc quan hệ biến đổi; (5) thiết kế reference model đơn giản nhưng độc lập với implementation; (6) áp dụng known-answer, differential, property-based và metamorphic testing khi kết quả chính xác khó xác định; (7) xử lý đúng sai số, tính ngẫu nhiên và trạng thái; và (8) review test để bảo đảm expected result có căn cứ, có thể giải thích và truy vết.

Bài thuộc chương **Căn cứ đánh giá** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một nguyên tắc quan trọng khi thiết kế test case: **kết quả mong đợi phải có căn cứ độc lập với cách implementation đang được kiểm tra tạo ra kết quả**.

## 1. Vì sao expected result cần độc lập?

Một test case thường có input, tiền điều kiện, hành động và kết quả mong đợi. Khi thực thi, test so sánh kết quả thực tế với expected result để quyết định pass hoặc fail. Nếu expected được tính bằng chính thuật toán đang kiểm thử, phép so sánh có thể trở nên vô nghĩa.

Ví dụ, sản phẩm có hàm tính giảm giá. Người viết test gọi chính hàm đó lần thứ hai để tạo expected:

~~~ts
const actual = calculateDiscount(order);
const expected = calculateDiscount(order);

expect(actual).toEqual(expected);
~~~

Test gần như chắc chắn pass nếu hai lần gọi giống nhau, kể cả khi hàm tính sai. Nó chỉ xác nhận một lần gọi cho kết quả giống lần gọi khác, chứ không xác nhận kết quả có đúng quy tắc nghiệp vụ hay không.

Một biến thể ít rõ ràng hơn là chép lại cùng công thức vào helper trong test:

~~~ts
function expectedDiscount(subtotal: number, rate: number) {
  return Math.round(subtotal * rate);
}

const actual = calculateDiscount(subtotal, rate);
expect(actual).toBe(expectedDiscount(subtotal, rate));
~~~

Nếu implementation và helper cùng dùng một công thức sai, test vẫn pass. Hai đoạn code nằm ở hai file khác nhau nhưng không độc lập về logic.

**Expected result cần được suy ra từ một căn cứ khác với thuật toán đang kiểm tra.** Căn cứ đó có thể là yêu cầu đã duyệt, quy tắc nghiệp vụ, bảng quyết định, dữ liệu chuẩn, ví dụ được tính độc lập, invariant hoặc một implementation tham chiếu có cách tiếp cận khác.

### 1.1. Test oracle là gì?

**Test oracle** là nguồn hoặc cơ chế giúp xác định kết quả đúng cho một phép kiểm thử. Oracle có thể cung cấp:
- giá trị đầu ra cụ thể;
- trạng thái hệ thống phải đạt;
- side effect được phép hoặc bị cấm;
- điều kiện bất biến phải luôn đúng;
- quan hệ giữa đầu vào và đầu ra;
- cách đánh giá kết quả khi không có một giá trị chính xác duy nhất.

Expected result là kết quả cụ thể mà test dùng để so sánh; test oracle là căn cứ hoặc cơ chế xác định kết quả đó.

Ví dụ:
- Oracle: chính sách coupon đã được PO phê duyệt.
- Expected: đơn đúng ngưỡng 500.000 VND đủ điều kiện và mức giảm là 50.000 VND theo quy tắc minh họa.
- Test: tạo đơn với dữ liệu đó, gọi API và xác minh phản hồi, tổng tiền, trạng thái coupon và lịch sử sử dụng.

Một oracle tốt phải phù hợp với mục tiêu, đáng tin cậy, có thể giải thích và không phụ thuộc vào chính đường code đang bị nghi ngờ.

### 1.2. Rủi ro common-mode failure

**Common-mode failure** xảy ra khi hai thành phần được kỳ vọng kiểm tra lẫn nhau cùng chịu ảnh hưởng bởi một nguyên nhân hoặc giả định sai. Trong kiểm thử, implementation và test oracle có thể cùng dùng:
- cùng công thức;
- cùng hàm helper;
- cùng thư viện;
- cùng hằng số sai;
- cùng bảng dữ liệu chưa được xác nhận;
- cùng cách parse ngày giờ;
- cùng quy tắc làm tròn bị hiểu nhầm.

Khi đó test không độc lập và lỗi chung có thể bị che khuất.

~~~mermaid
flowchart TD
  A["Quy tắc nghiệp vụ bị hiểu sai"] --> B["Implementation dùng công thức sai"]
  A --> C["Test helper sao chép cùng công thức"]
  B --> D["Actual sai"]
  C --> E["Expected sai theo cùng cách"]
  D --> F{"So sánh actual với expected"}
  E --> F
  F --> G["Test có thể PASS dù hành vi sai"]
~~~

Ví dụ, đặc tả nói “khách đã dùng một lần thì không được dùng tiếp”, nhưng cả code lẫn test đều hiểu điều kiện cho phép là số lượt đã dùng nhỏ hơn hoặc bằng giới hạn. Test pass không chứng minh chính sách đúng; nó chỉ chứng minh hai phần cùng diễn giải một giả định.

### 1.3. Điều gì cần độc lập?

Không phải mọi dòng code trong test đều phải khác implementation. Điều quan trọng là **căn cứ quyết định đúng/sai** không được sao chép máy móc từ logic đang kiểm.

Cần xem xét độc lập:
- nguồn quy tắc và expected;
- cách tính hoặc chuyển đổi dữ liệu;
- thư viện dùng để xác định kết quả;
- dữ liệu tham chiếu;
- điều kiện và ngưỡng;
- trạng thái/side effect được xác minh.

Test framework, assertion library hoặc công cụ gửi request có thể dùng chung với hệ thống nếu phù hợp. Rủi ro nằm ở việc dùng chung chính logic tạo kết quả mà test muốn xác minh.

## 2. Những cách tạo expected dễ làm test mất tính độc lập

### 2.1. Gọi lại chính hàm đang kiểm thử

Đây là trường hợp trực tiếp nhất: actual và expected đều được tạo từ cùng một function hoặc method. Test không có nguồn sự thật bên ngoài implementation.

**Không nên:**

~~~ts
const expected = pricingService.calculateTotal(cart);
const actual = await checkoutApi.getTotal(cart);

expect(actual.total).toBe(expected);
~~~

Nếu API và pricingService dùng chung cùng thuật toán sai, so sánh không phát hiện được defect.

Cách tốt hơn là lấy expected từ ví dụ đã được nghiệp vụ xác nhận hoặc bảng kết quả độc lập:

~~~ts
const expected = {
  subtotal: 500000,
  discount: 50000,
  total: 450000
};

const actual = await checkoutApi.getTotal(cart);

expect(actual).toEqual(expected);
~~~

Các số trong ví dụ phải được tính từ quy tắc đã duyệt, không được sao chép từ output hiện tại của sản phẩm rồi mặc định đó là đúng.

### 2.2. Chép nguyên thuật toán vào helper của test

Tách code sang file khác không tạo ra tính độc lập nếu logic vẫn giống hệt. Ví dụ:
- sản phẩm dùng binary search;
- test helper cũng chép binary search với cùng điều kiện biên;
- cả hai đều bỏ qua phần tử cuối vì cùng lỗi chỉ số.

Hoặc:
- sản phẩm tính thuế bằng một chuỗi điều kiện;
- test helper chép cùng các nhánh và cùng thứ tự;
- cả hai bỏ sót một bậc thuế.

Một reference model có thể được viết bằng code, nhưng cần khác về cách tiếp cận, đơn giản hơn và dựa trên quy tắc độc lập. Phần sau sẽ trình bày cách làm.

### 2.3. Dùng chung thư viện hoặc wrapper có thể chứa cùng defect

Nếu sản phẩm dùng thư viện A để parse timestamp và test cũng dùng thư viện A để tạo expected, test có thể bỏ sót lỗi trong cách thư viện xử lý timezone hoặc daylight saving time.

Ví dụ:
- Implementation parse ngày từ chuỗi bằng thư viện X.
- Test tạo expected bằng thư viện X với cùng locale/timezone.
- Cả hai cùng hiểu một timestamp theo múi giờ sai.

Khi kiểm tra thư viện hoặc tích hợp, nên đối chiếu với dữ liệu chuẩn độc lập, giá trị known-answer, quy tắc đã duyệt hoặc một công cụ khác có nguồn gốc độc lập.

### 2.4. Lấy output hiện tại làm expected mà không xác minh

Snapshot hoặc golden master có thể hữu ích, nhưng nếu nhóm chỉ chạy implementation hiện tại, lưu output rồi gọi đó là expected, defect hiện có có thể được đóng băng thành chuẩn.

Ví dụ:
1. Chạy hàm tính phí.
2. Lưu kết quả vào file snapshot.
3. Những lần sau so sánh output với snapshot.
4. Test pass vì implementation vẫn tạo ra kết quả sai cũ.

Golden data chỉ đáng tin khi nguồn được xác minh: nghiệp vụ duyệt, dữ liệu tham chiếu có thẩm quyền, kết quả tính độc lập hoặc bản ghi đã được kiểm toán.

### 2.5. Dùng cùng hằng số hoặc cấu hình sai ở hai phía

Nếu sản phẩm và test cùng đọc một constant có giá trị sai, test có thể không phát hiện vấn đề.

Ví dụ:
- yêu cầu giới hạn tối đa là 10 lần;
- constant trong code vô tình đặt là 100;
- test lấy expected limit từ chính constant đó;
- test xác nhận 100 lần là hợp lệ.

Expected nên đến từ test basis hoặc fixture được duyệt. Nếu test cần xác minh chính cấu hình, expected phải độc lập với cấu hình đang kiểm.

## 3. Tìm nguồn expected độc lập từ đâu?

Không có một nguồn duy nhất phù hợp cho mọi bài toán. Chọn oracle theo loại yêu cầu và rủi ro.

### 3.1. Đặc tả và quy tắc nghiệp vụ đã được phê duyệt

Đây thường là nguồn chính cho hành vi nghiệp vụ:
- yêu cầu chức năng;
- acceptance criteria;
- bảng quyết định;
- hợp đồng API;
- chính sách tính phí;
- quy tắc quyền;
- state transition;
- quy định thời hạn và dữ liệu.

Cần xác định phiên bản, người có thẩm quyền và điều kiện áp dụng. Một câu mô tả mơ hồ không đủ làm oracle chỉ vì nó nằm trong tài liệu chính thức.

Ví dụ, chính sách ghi “từ 500.000 VND trở lên”. Expected cho các điểm biên được xác định từ ý nghĩa của từ “trở lên”: 499.999 bị từ chối; 500.000 và 500.001 đủ điều kiện nếu các điều kiện khác thỏa mãn.

### 3.2. Ví dụ được nghiệp vụ xác nhận

Một số quy tắc khó mô tả hoàn toàn bằng văn bản. Có thể yêu cầu chuyên gia nghiệp vụ cung cấp ví dụ đầu vào/đầu ra:
- giá trị trước và sau giảm;
- phí hủy theo thời điểm;
- trạng thái giao dịch sau callback;
- quyền của từng vai trò;
- cách xử lý dữ liệu thiếu.

Ví dụ phải có nguồn, người xác nhận và phạm vi. Tránh dùng ví dụ ngẫu nhiên được tạo bởi chính implementation.

### 3.3. Bảng quyết định và dữ liệu chuẩn

Bảng quyết định liệt kê các điều kiện và kết quả đã được xác nhận. Nó hữu ích khi nhiều quy tắc kết hợp.

Ví dụ coupon:
- coupon còn hạn?
- khách còn lượt?
- đơn đạt ngưỡng?
- sản phẩm có được áp mã?
- kết quả chấp nhận hay từ chối?

Một bảng expected nhỏ nhưng có phê duyệt có thể độc lập và dễ review hơn một helper dài chép lại logic sản phẩm.

### 3.4. Known-answer test vectors

**Known-answer test** sử dụng bộ input/output đã được xác định từ một nguồn tham chiếu đáng tin cậy. Phù hợp với:
- thuật toán mật mã;
- hash;
- checksum;
- encoding;
- parser;
- chuyển đổi chuẩn;
- thuật toán số có bộ dữ liệu chuẩn.

Ví dụ, khi kiểm tra một implementation SHA-256, dùng test vector công bố trong tiêu chuẩn hoặc tài liệu kỹ thuật có thẩm quyền, với input và digest kỳ vọng cố định. Không tạo expected bằng cách gọi cùng thư viện crypto đang kiểm thử.

Khi dùng test vector, phải xác nhận:
- thuật toán và phiên bản đúng;
- encoding của input;
- format output;
- padding/parameter;
- mode và cấu hình;
- nguồn tham chiếu.

Một test vector sai định dạng có thể làm test fail dù implementation đúng.

### 3.5. Dữ liệu lịch sử đã được kiểm chứng

Dữ liệu lịch sử có thể làm oracle nếu:
- nguồn đáng tin cậy;
- kết quả đã được xác nhận;
- bối cảnh và quy tắc không thay đổi;
- dữ liệu đã được làm sạch hoặc ẩn danh phù hợp;
- có thể tái hiện điều kiện.

Không nên coi mọi dữ liệu production là expected đúng. Dữ liệu thật có thể chứa defect, ngoại lệ, thao tác sửa tay hoặc quy tắc cũ.

### 3.6. Invariant và quy luật toán học

Khi không biết chính xác output cho mọi input, có thể xác định các điều kiện phải luôn đúng:
- tổng phân bổ bằng tổng ban đầu;
- số dư không âm;
- số phần tử sau lọc không lớn hơn số phần tử trước lọc;
- trạng thái terminal không tự quay về trạng thái khởi tạo nếu contract cấm;
- mã hóa rồi giải mã khôi phục dữ liệu;
- sắp xếp không làm mất hoặc tạo thêm phần tử.

Invariant cần được suy ra từ đặc tả và domain. Không được tự giả định một quy luật có vẻ hợp lý nhưng nghiệp vụ không yêu cầu.

## 4. Thiết kế reference model độc lập

**Reference model** là mô hình tham chiếu dùng để xác định hoặc kiểm tra kết quả của implementation. Nó có thể là một phiên bản đơn giản của quy tắc, được xây dựng độc lập và chỉ dùng trong test.

Reference model hữu ích khi:
- implementation tối ưu phức tạp;
- có nhiều đường xử lý;
- không thể viết trước expected cho mọi tổ hợp;
- cần so sánh nhiều input;
- muốn giảm nguy cơ cùng mắc một lỗi.

### 4.1. Nguyên tắc xây reference model

1. Bắt đầu từ đặc tả hoặc quy tắc nghiệp vụ, không bắt đầu bằng việc đọc rồi chép code sản phẩm.
2. Chọn cách biểu diễn đơn giản, dễ review.
3. Nếu có thể, dùng cách tiếp cận khác implementation.
4. Tránh dùng chung helper chứa logic đang kiểm.
5. Review reference model như một sản phẩm cần kiểm thử.
6. Xác minh model bằng ví dụ known-answer và trường hợp biên.
7. Giới hạn phạm vi và kích thước input nếu model chậm.
8. Ghi rõ model không thay thế xác nhận nghiệp vụ.

### 4.2. Ví dụ: kiểm tra tổng tiền và giảm giá

Giả sử chính sách đã duyệt:
- đơn đủ điều kiện từ 500.000 VND;
- giảm 10%;
- phần giảm được làm tròn xuống đơn vị VND;
- không có phí hoặc giới hạn khác trong ví dụ này.

Implementation có thể phức tạp vì kết hợp coupon, sản phẩm loại trừ, thuế và phí. Test model có thể dùng một bảng kết quả nhỏ đã tính độc lập:

| Tổng đủ điều kiện | Expected giảm | Expected sau giảm |
|---:|---:|---:|
| 499.999 | 0 | 499.999 |
| 500.000 | 50.000 | 450.000 |
| 500.005 | 50.000 | 450.005 |
| 500.010 | 50.001 | 450.009 |
| 600.000 | 60.000 | 540.000 |

Các giá trị được suy ra từ quy tắc đã nêu. Nếu hệ thống dùng quy tắc làm tròn khác, bảng phải được sửa theo chính sách thật trước khi dùng.

### 4.3. Ví dụ reference model có cách tiếp cận khác

Giả sử implementation tính tổng các khoản theo một pipeline tối ưu hóa, còn test cần xác minh phân bổ một khoản phí cho các dòng hóa đơn.

Reference model cho tập input nhỏ có thể duyệt từng dòng, tính theo quy tắc được mô tả và kiểm tổng cuối. Implementation sản phẩm có thể dùng vectorization hoặc batch processing. Hai cách có cấu trúc khác nhau giúp giảm nguy cơ cùng mắc một lỗi cấu trúc, nhưng vẫn phải kiểm tra model bằng ví dụ được duyệt.

Reference model không tự động độc lập chỉ vì nó được viết trong test. Nếu người viết chép cùng thuật toán, cùng thứ tự điều kiện và cùng cách làm tròn, nguy cơ common-mode vẫn còn.

## 5. Dùng expected cố định cho các trường hợp có giá trị chuẩn

Với nhiều chức năng, một tập ví dụ được chọn kỹ tạo oracle đơn giản và rõ ràng.

### 5.1. Boundary values

Ví dụ yêu cầu giới hạn số lần thử mật khẩu là 5:
- 4 lần sai: tài khoản chưa bị khóa;
- lần sai thứ 5: trạng thái theo chính sách đã duyệt;
- lần thứ 6: hành vi phải theo contract, ví dụ từ chối tiếp;
- sau thời gian khóa: mở lại theo quy tắc.

Expected phải được ghi rõ cho từng điểm biên. Không lấy giới hạn từ config đang được kiểm nếu mục tiêu là xác minh config đó đúng.

### 5.2. Bảng ví dụ cho phân loại

Nếu hệ thống phân loại đơn hàng theo giá trị:
- dưới 100.000: nhỏ;
- từ 100.000 đến dưới 500.000: vừa;
- từ 500.000 trở lên: lớn.

Bảng expected cố định:

| Giá trị | Nhóm mong đợi |
|---:|---|
| 99.999 | Nhỏ |
| 100.000 | Vừa |
| 499.999 | Vừa |
| 500.000 | Lớn |
| 500.001 | Lớn |

Test có thể phát hiện lỗi điều kiện biên nếu expected được xây từ chính sách, không từ hàm phân loại.

### 5.3. Khi nào expected cố định không đủ?

Một bảng nhỏ không bao phủ hết không gian input. Với thuật toán có nhiều tổ hợp hoặc dữ liệu lớn, cần kết hợp:
- test case đại diện;
- partition và boundary;
- reference model;
- property/invariant;
- metamorphic relation;
- differential testing;
- exploratory testing theo rủi ro.

Expected cố định rất rõ ràng nhưng số lượng hữu hạn. Nó là một phần chiến lược oracle, không phải giải pháp duy nhất.

## 6. Property-based testing: kiểm tra thuộc tính thay vì liệt kê mọi output

**Property-based testing** tạo nhiều input theo miền đã chọn và kiểm tra các thuộc tính phải đúng với mọi input hợp lệ. Thuộc tính cần được suy ra từ đặc tả độc lập với implementation.

Ví dụ với hàm sắp xếp:
- output có cùng số phần tử như input;
- mọi phần tử input xuất hiện đúng số lần trong output;
- output có thứ tự không giảm;
- gọi sort trên output đã sắp xếp lần nữa không thay đổi kết quả.

Các thuộc tính này không cần biết trước output chính xác cho từng mảng ngẫu nhiên, nhưng chúng phải được kiểm tra đúng cách.

### 6.1. Ví dụ thuộc tính cho phép cộng

Nếu hàm tính tổng nhận danh sách số nguyên:
- tổng danh sách rỗng theo quy ước là 0;
- thêm một phần tử x làm tổng thay đổi đúng x;
- hoán vị thứ tự phần tử không đổi tổng.

Không nên chỉ viết thuộc tính bằng cách gọi lại hàm sum để tạo expected. Hãy biểu diễn thuộc tính theo quy tắc toán học độc lập hoặc dùng ví dụ tham chiếu.

### 6.2. Thuộc tính phải đúng theo domain

Một thuộc tính toán học có thể không đúng trong implementation do kiểu dữ liệu hoặc domain:
- phép cộng số thực dấu phẩy động có thể không kết hợp chính xác;
- phép trừ số nguyên có thể overflow;
- tổng tiền có quy tắc rounding;
- thứ tự kết quả có thể phụ thuộc locale;
- dữ liệu null có thể không nằm trong miền hợp lệ.

Định nghĩa miền input và tolerance rõ ràng. Không áp dụng một property tổng quát mà bỏ qua quy tắc sản phẩm.

### 6.3. Sinh dữ liệu và tái hiện lỗi

Property-based test nên:
- giới hạn miền input theo đặc tả;
- tạo cả dữ liệu biên và dữ liệu thông thường;
- ghi seed hoặc input gây lỗi;
- shrink input để tìm trường hợp nhỏ nhất có thể tái hiện;
- lưu regression case sau khi phát hiện defect;
- tránh generator chỉ tạo dữ liệu “đẹp” hoặc không đại diện.

Một test ngẫu nhiên không thể tái hiện là khó điều tra. Lưu seed và input giúp chuyển failure thành test case ổn định.

## 7. Metamorphic testing: kiểm tra quan hệ giữa nhiều lần chạy

Khi khó biết chính xác output cho một input, có thể kiểm tra một quan hệ phải đúng giữa nhiều input/output. Cách này gọi là **metamorphic testing**.

Một metamorphic relation gồm:
- input ban đầu;
- phép biến đổi input;
- quan hệ mong đợi giữa output ban đầu và output sau biến đổi.

### 7.1. Ví dụ: sắp xếp

Với hàm sort:
- đầu vào A và đầu vào B là hai hoán vị của cùng tập phần tử;
- output sau sort phải giống nhau nếu quy tắc sắp xếp xác định;
- sắp xếp một output đã sắp xếp lần nữa không đổi kết quả.

Không cần dùng chính hàm sort để tạo expected. Quan hệ được suy ra từ đặc tả rằng sort phải sắp xếp ổn định theo một thứ tự xác định và bảo toàn phần tử.

### 7.2. Ví dụ: tìm kiếm

Nếu tìm kiếm theo từ khóa:
- thêm một bản ghi không khớp điều kiện không được làm tăng số kết quả phù hợp;
- đổi thứ tự dữ liệu nguồn không nên làm thay đổi tập kết quả nếu API không cam kết thứ tự theo nguồn;
- thêm một bản ghi khớp phải làm kết quả tăng theo quy tắc phân trang đã định.

Cần hiểu semantics của tìm kiếm, ranking, pagination và eventual consistency. Không áp dụng quan hệ đơn giản nếu sản phẩm có scoring hoặc giới hạn kết quả.

### 7.3. Ví dụ: mã hóa và giải mã

Với encode/decode:
- decode(encode(x)) phải khôi phục x trong miền dữ liệu được hỗ trợ;
- encode cùng input có thể phải cho cùng output hoặc có thể khác nếu có nonce/salt ngẫu nhiên theo thiết kế;
- dữ liệu bị sửa phải bị phát hiện nếu định dạng yêu cầu integrity check.

Không nên yêu cầu ciphertext giống nhau khi thuật toán được thiết kế ngẫu nhiên. Metamorphic relation phải phù hợp với đặc tính bảo mật và contract.

### 7.4. Ví dụ: phân trang

Nếu một danh sách có thứ tự ổn định:
- ghép các trang không chồng lặp phải tạo lại tập kết quả tương đương danh sách đầy đủ;
- không bỏ sót hoặc nhân đôi phần tử giữa các trang;
- thay đổi page size không làm mất dữ liệu trong cùng snapshot.

Nếu dữ liệu thay đổi giữa các lần gọi và API không dùng snapshot cursor, quan hệ cần điều chỉnh. Test không được giả định một snapshot bất biến khi hệ thống không cam kết điều đó.

### 7.5. Giới hạn của metamorphic testing

Một quan hệ sai có thể làm test báo lỗi giả; một quan hệ quá yếu có thể bỏ sót defect. Cần:
- xác nhận quan hệ từ đặc tả;
- kiểm tra miền áp dụng;
- xem xét ngoại lệ;
- kết hợp với known-answer test;
- không dùng metamorphic test làm bằng chứng duy nhất cho các hành vi rủi ro cao.

## 8. Differential testing: so sánh các implementation độc lập

**Differential testing** so sánh kết quả từ hai hoặc nhiều implementation được kỳ vọng tương đương.

Ví dụ:
- implementation mới và implementation tham chiếu;
- hai thư viện độc lập cùng triển khai một chuẩn;
- hai engine xử lý cùng bộ dữ liệu;
- phiên bản trước và sau khi thay đổi nếu contract không đổi.

### 8.1. Khi nào hữu ích?

- parser hoặc serializer;
- thuật toán số;
- engine truy vấn;
- bộ chuyển đổi định dạng;
- thư viện tương thích chuẩn;
- migration hoặc thay đổi runtime;
- implementation tối ưu so với reference model chậm nhưng đơn giản.

### 8.2. Điều kiện để phép so sánh có giá trị

- Hai implementation độc lập về logic và nguồn lỗi ở mức phù hợp.
- Cùng tuân thủ một đặc tả đã xác định.
- Input và cấu hình tương đương.
- So sánh đúng semantics, không chỉ byte-for-byte khi format cho phép khác nhau.
- Khác biệt được điều tra thay vì tự động coi một bên là đúng.

Nếu cả hai implementation gọi cùng thư viện hoặc cùng helper, chúng có thể cùng mắc lỗi. Nếu một implementation là phiên bản cũ, nó cũng có thể chứa defect đã tồn tại. Differential testing cần oracle bổ sung cho những trường hợp không biết bên nào đúng.

### 8.3. Ví dụ so sánh parser

Một parser mới được so với parser tham chiếu trên cùng bộ tài liệu:
- cấu trúc dữ liệu sau parse;
- lỗi cú pháp;
- vị trí lỗi;
- xử lý Unicode;
- giá trị null/number;
- thứ tự phần tử nếu chuẩn có quy định.

Nếu hai parser khác nhau, kiểm tra tiêu chuẩn và known-answer trước khi kết luận parser mới sai. Không lấy output của phiên bản cũ làm chuẩn tuyệt đối nếu phiên bản cũ chưa được xác minh.

## 9. Chọn oracle theo loại bài toán

| Bài toán | Oracle phù hợp | Cần chú ý |
|---|---|---|
| Quy tắc nghiệp vụ | Đặc tả, acceptance criteria, bảng quyết định | Nguồn có thẩm quyền và phiên bản |
| Tính tiền/phí | Ví dụ được duyệt, bảng expected, reference model độc lập | Precision, rounding, currency |
| Thuật toán chuẩn | Known-answer vectors từ tiêu chuẩn đáng tin cậy | Version, encoding, parameter |
| Sắp xếp/lọc | Expected cố định, invariant, metamorphic relation | Duplicate, stable order, pagination |
| Ngày giờ/lịch | Ví dụ đã xác nhận, timezone/locale test vectors | DST, leap year, clock, timezone |
| Migration | Snapshot dữ liệu đã kiểm chứng, invariant, reconciliation | Dữ liệu cũ, mapping, số lượng và quan hệ |
| Hệ thống phân tán | State invariants, contract, event history | Ordering, retry, duplicate, eventual consistency |
| Machine learning/scoring | Labeled dataset được quản lý, metric và tolerance | Drift, bias, sampling, threshold |
| Kết quả ngẫu nhiên | Seed, phân phối, property thống kê | Không so output chính xác khi contract cho phép ngẫu nhiên |
| Giao diện | Acceptance criteria, accessibility rules, usability task | Visual snapshot không thay thế trải nghiệm người dùng |

Không có một oracle duy nhất cho mọi hệ thống. Một ca có thể dùng nhiều nguồn: expected value cho output, invariant cho state và audit record cho side effect.

## 10. Xử lý số thực, tiền và sai số

Các phép tính số có thể tạo khác biệt do biểu diễn, precision và rounding. Test cần dựa vào quy tắc miền thay vì sao chép phép tính của implementation.

### 10.1. Không dùng so sánh chính xác khi domain cho phép sai số

Với phép tính số thực, kết quả có thể gần expected nhưng không bằng tuyệt đối do biểu diễn dấu phẩy động. Có thể dùng:
- absolute tolerance;
- relative tolerance;
- ULP-based comparison trong trường hợp chuyên biệt;
- miền giá trị được quy định.

Tolerance phải xuất phát từ yêu cầu và độ chính xác được chấp nhận, không chọn tùy tiện để test pass.

### 10.2. Tiền tệ cần quy tắc rõ

Đối với tiền:
- xác định đơn vị lưu trữ (minor units hoặc decimal);
- xác định precision;
- xác định rounding mode;
- xác định thứ tự áp dụng discount, tax, fee;
- xác định cách phân bổ phần dư;
- xác định currency và quy tắc theo từng currency.

Nếu sản phẩm dùng decimal library, test không nên tạo expected bằng cùng helper tính tiền của sản phẩm. Dùng ví dụ đã được duyệt và kiểm tổng theo quy tắc.

### 10.3. Kiểm tra sai số tích lũy

Một phép tính riêng lẻ có thể nằm trong tolerance nhưng chuỗi nhiều phép tính gây sai số lớn. Test nên bao phủ:
- số lượng dòng lớn;
- giá trị rất nhỏ và rất lớn;
- nhiều lần cộng/trừ;
- chia đều và phần dư;
- chuyển đổi currency nếu có;
- làm tròn ở từng bước so với cuối cùng.

Expected cần dựa trên chính sách làm tròn đã được xác nhận.

## 11. Oracle cho dữ liệu thời gian, trạng thái và hệ thống bất đồng bộ

### 11.1. Ngày giờ và múi giờ

Không nên tạo expected bằng cùng thư viện date/time đang kiểm nếu mục tiêu là xác minh thư viện đó.

Sử dụng:
- test vector đã được xác nhận;
- timestamp UTC cố định;
- timezone rõ ràng;
- ví dụ ngày nhuận;
- ranh giới chuyển ngày;
- daylight saving time nếu miền hỗ trợ;
- clock abstraction để cố định thời điểm.

Ví dụ, nếu chính sách quy định coupon hết hạn lúc 00:00 UTC ngày 1/7, expected phải ghi rõ thời điểm và timezone. Không dựa vào timezone mặc định của máy chạy test.

### 11.2. Trạng thái và side effect

Với workflow bất đồng bộ, expected không chỉ là response ngay lập tức. Có thể cần xác minh:
- state transition hợp lệ;
- event được phát đúng;
- không phát event trùng;
- eventual consistency trong thời hạn cho phép;
- retry không tạo side effect lặp;
- trạng thái terminal không bị quay lui trái contract.

Một oracle tốt kết hợp state invariant, event history và deadline. Không dùng cùng state machine implementation để tính expected state nếu mục tiêu là kiểm state machine đó.

### 11.3. Kết quả không xác định ngay

Với job nền hoặc queue:
- định nghĩa trạng thái chờ;
- xác định điều kiện hoàn tất;
- đặt timeout test dựa trên SLA/test environment;
- kiểm tra retry và dead-letter;
- thu correlation ID;
- phân biệt chậm hợp lệ với không xử lý.

Expected có thể là “trong 30 giây, job phải chuyển sang trạng thái hoàn tất hoặc lỗi có thể xử lý” thay vì yêu cầu một timestamp chính xác.

## 12. Thiết kế test case có oracle độc lập

Một test case tốt phải giải thích được expected đến từ đâu.

### 12.1. Các trường cần ghi

- **Test ID/title:** định danh và mô tả hành vi.
- **Objective:** điều muốn xác minh.
- **Test basis:** yêu cầu, policy, contract hoặc invariant.
- **Oracle source:** nguồn tạo expected.
- **Precondition:** trạng thái ban đầu.
- **Input/data:** dữ liệu sử dụng.
- **Action:** thao tác.
- **Expected output:** kết quả trả về.
- **Expected state:** trạng thái cần đạt.
- **Expected side effect:** event, log, record hoặc tác động được phép/bị cấm.
- **Tolerance/condition:** ngưỡng hoặc điều kiện thời gian nếu có.
- **Evidence:** cách chứng minh kết quả.
- **Independence note:** cách bảo đảm expected không lấy từ implementation đang kiểm.

### 12.2. Ví dụ test case tính giảm giá

| Trường | Nội dung |
|---|---|
| ID | PRICE-BOUNDARY-02 |
| Objective | Xác minh đơn đúng ngưỡng được áp dụng coupon |
| Test basis | Chính sách coupon đã được PO duyệt |
| Oracle source | Bảng quyết định và ví dụ expected được nghiệp vụ xác nhận |
| Precondition | Coupon còn hạn, khách còn lượt, không có sản phẩm bị loại |
| Input | Subtotal đủ điều kiện: 500.000 VND; discount rate: 10% |
| Action | Gửi yêu cầu tính/áp coupon |
| Expected output | Chấp nhận coupon; discount = 50.000 VND |
| Expected state | Total = 450.000 VND; usage count tăng đúng một lần theo contract |
| Expected side effect | Không tạo giao dịch thanh toán; event coupon-applied chỉ phát theo contract |
| Evidence | API response, order readback, coupon usage và event trace |
| Independence note | Expected lấy từ chính sách và phép tính được duyệt, không gọi pricing helper của sản phẩm |

### 12.3. Kiểm tra nhiều chiều của kết quả

Một ca có thể pass output nhưng sai state. Ví dụ API trả total đúng nhưng ghi usage count hai lần. Vì vậy, tùy rủi ro, expected nên gồm:
- response;
- persisted state;
- side effects;
- audit;
- tính nhất quán giữa các thành phần.

## 13. Review tính độc lập của test oracle

Trong code review hoặc test review, hãy đặt câu hỏi:

1. Expected result đến từ nguồn nào?
2. Nguồn đó có được phê duyệt hoặc xác minh không?
3. Có gọi lại chính function hoặc helper đang kiểm để tính expected không?
4. Có dùng chung thư viện chứa logic cần xác minh không?
5. Có sao chép cùng điều kiện, thứ tự nhánh hoặc hằng số không?
6. Nếu implementation có một defect hợp lý, test này có thể vẫn pass không?
7. Có trường hợp biên hoặc ví dụ known-answer để xác minh oracle?
8. Với output không xác định chính xác, invariant/metamorphic relation có căn cứ không?
9. Test có kiểm cả state và side effect quan trọng không?
10. Khi expected thay đổi, có biết requirement/owner nào cần phê duyệt không?

### 13.1. Dấu hiệu cần xem lại

- Expected được tính bằng cùng service hoặc package.
- Test chỉ assert actual bằng một hàm helper sao chép code sản phẩm.
- Snapshot được sinh tự động từ output hiện tại mà không review.
- Test lấy threshold từ cùng config đang kiểm.
- Test dùng cùng parser/timezone library để tạo input và expected.
- Reference model được copy từ implementation rồi đổi tên.
- Property chỉ lặp lại điều kiện của code thay vì mô tả quy tắc độc lập.
- Không có liên kết tới nguồn expected hoặc người xác nhận.

### 13.2. Cách ghi nhận ngoại lệ

Đôi khi không thể tạo oracle hoàn toàn độc lập với chi phí hợp lý. Hãy ghi:
- phần logic dùng chung;
- lý do chấp nhận;
- rủi ro common-mode;
- bằng chứng bù như known-answer, manual review hoặc test khác;
- người phê duyệt;
- thời điểm xem lại.

Mục tiêu là minh bạch giới hạn bằng chứng, không giả vờ test có độ độc lập mà thực tế không có.

## 14. Ví dụ xuyên suốt: test một thuật toán phân bổ phí

### 14.1. Yêu cầu

Một đơn hàng có phí dịch vụ 10.000 VND được phân bổ cho các dòng hàng theo giá trị từng dòng. Quy tắc:
- phần phí của mỗi dòng tính theo tỷ trọng giá trị dòng trên tổng giá trị hàng;
- kết quả từng dòng làm tròn xuống đơn vị VND;
- phần còn dư được phân bổ từng đồng theo thứ tự dòng hàng có phần thập phân lớn hơn; nếu bằng nhau, ưu tiên dòng xuất hiện trước;
- tổng phí phân bổ phải đúng bằng 10.000 VND.

### 14.2. Anti-pattern: chép thuật toán vào expected

Giả sử implementation có hàm allocateFee. Test gọi hàm này để tính expected, hoặc copy toàn bộ cách chia tỷ trọng, floor và phân bổ phần dư sang helper test. Nếu code quên xử lý trường hợp phần thập phân bằng nhau, helper có thể mắc cùng lỗi.

Test có thể pass dù thứ tự phân bổ sai.

### 14.3. Oracle độc lập

Với một ví dụ nhỏ đã tính thủ công và được review:

| Dòng | Giá trị hàng | Tỷ trọng | Phí trước làm tròn | Phí expected |
|---|---:|---:|---:|---:|
| A | 5.000 | 50% | 5.000 | 5.000 |
| B | 3.000 | 30% | 3.000 | 3.000 |
| C | 2.000 | 20% | 2.000 | 2.000 |
| **Tổng** | **10.000** | **100%** | **10.000** | **10.000** |

Ví dụ này kiểm tra trường hợp không có phần dư. Nhóm cần thêm một ví dụ có phần dư để kiểm quy tắc tie-break:

| Dòng | Giá trị hàng | Phần phí lý tưởng | Sau floor |
|---|---:|---:|---:|
| A | 1 | 3,333... | 3 |
| B | 1 | 3,333... | 3 |
| C | 1 | 3,333... | 3 |
| **Tổng** | **3** | **10** | **9** |

Với phí 10 VND và ba dòng có giá trị bằng nhau:
- mỗi dòng nhận lý tưởng 3,333... VND;
- floor từng dòng được 3, 3, 3;
- còn 1 VND;
- ba phần thập phân bằng nhau nên dòng A nhận đồng còn dư theo thứ tự xuất hiện;
- expected: A=4, B=3, C=3.

Bảng expected này được tính từ quy tắc đã duyệt, không gọi thuật toán allocateFee của sản phẩm.

### 14.4. Các thuộc tính bổ sung

Ngoài expected cụ thể, có thể kiểm:
- tổng phí phân bổ luôn bằng 10.000 VND;
- không dòng nào nhận phí âm;
- thay đổi thứ tự dòng chỉ làm thay đổi tie-break khi phần dư bằng nhau theo quy tắc;
- nếu giá trị một dòng tăng và các điều kiện khác giữ nguyên, tỷ trọng của dòng đó không giảm;
- tổng giá trị hàng bằng 0 phải được xử lý theo contract rõ ràng.

Các thuộc tính cần được nghiệp vụ xác nhận. Ví dụ "tỷ trọng không giảm" chỉ đúng khi tổng và các điều kiện khác được giữ như giả định.

## 15. Bài thực hành: kiểm tra hàm tính phí vận chuyển

### Bối cảnh

Đặc tả đã được duyệt:
- đơn dưới 200.000 VND chịu phí vận chuyển 25.000 VND;
- đơn từ 200.000 VND trở lên được miễn phí;
- khách thuộc vùng xa chịu phụ phí 10.000 VND;
- đơn bị hủy trước khi bàn giao cho đơn vị vận chuyển không thu phí;
- mọi khoản phí được lưu theo đơn vị VND nguyên.

Implementation:

~~~ts
function shippingFee(subtotal, remoteArea, cancelled) {
  if (cancelled) return 0;

  let fee = subtotal > 200000 ? 0 : 25000;

  if (remoteArea) {
    fee += 10000;
  }

  return fee;
}
~~~

Một test hiện tại được viết:

~~~ts
const expected = shippingFee(
  subtotal,
  remoteArea,
  cancelled
);

expect(actual).toBe(expected);
~~~

### 15.1. Nhiệm vụ

1. Giải thích vì sao test hiện tại không có oracle độc lập.
2. Xác định defect có thể có khi đối chiếu code với đặc tả.
3. Tạo bảng expected cho các trường hợp biên và tổ hợp quan trọng.
4. Đề xuất một reference model hoặc bộ dữ liệu expected độc lập.
5. Nêu invariant/thuộc tính có thể kiểm thêm.
6. Chỉ ra rủi ro nếu test helper copy nguyên logic của shippingFee.
7. Viết lại test case với trường Oracle source và Evidence.

### 15.2. Gợi ý phân tích

**Vấn đề của test hiện tại:** expected được tính bằng chính function đang kiểm. Nếu điều kiện ngưỡng sai, cả actual và expected đều sai giống nhau, test vẫn pass.

**Defect có thể phát hiện:** đặc tả nói đơn từ 200.000 VND trở lên được miễn phí, nhưng implementation dùng điều kiện lớn hơn. Đơn đúng 200.000 VND sẽ bị tính phí cơ bản.

**Bảng expected minh họa:**

| Subtotal | Vùng xa | Đã hủy trước bàn giao | Expected |
|---:|---|---|---:|
| 199.999 | Không | Không | 25.000 |
| 200.000 | Không | Không | 0 |
| 200.001 | Không | Không | 0 |
| 199.999 | Có | Không | 35.000 |
| 200.000 | Có | Không | 10.000 |
| 200.001 | Có | Không | 10.000 |
| 199.999 | Có | Có | 0 |
| 200.000 | Không | Có | 0 |

Các giá trị phải được đối chiếu lại với chính sách phí và định nghĩa thời điểm hủy. Nếu phụ phí vùng xa có ngoại lệ khi hủy, đặc tả cần làm rõ trước khi chốt expected.

**Thuộc tính bổ sung:**
- Khi đơn bị hủy trước bàn giao, phí theo quy tắc này bằng 0.
- Với cùng vùng và trạng thái hủy, tăng subtotal qua ngưỡng không làm phí cơ bản tăng.
- Phí vùng xa chênh đúng 10.000 VND so với vùng thường khi cả hai trường hợp còn đủ điều kiện tính phí.
- Kết quả luôn là số nguyên không âm.
- API và bản ghi đơn phải nhất quán về phí.

**Reference model:** dùng bảng expected độc lập hoặc một biểu diễn quyết định đơn giản được review từ đặc tả. Không copy hàm shippingFee rồi đổi tên.

**Test case mẫu:**

~~~text
ID: SHIP-FEE-BOUNDARY-01
Objective: Xác minh miễn phí tại đúng ngưỡng
Test basis: Chính sách vận chuyển đã được duyệt
Oracle source: Bảng expected được tính và review độc lập
Precondition: Đơn hợp lệ, không bị hủy, khu vực thường
Input: Subtotal = 200.000 VND
Action: Yêu cầu hệ thống tính phí
Expected output: Shipping fee = 0 VND
Expected state: Order lưu shipping fee = 0
Evidence: API response và order readback
Independence: Expected lấy từ chính sách và bảng ví dụ, không gọi shippingFee
~~~

## 16. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Tại sao không đáng tin | Cách khắc phục |
|---|---|---|
| Gọi lại function để tạo expected | Actual và expected cùng nguồn | Dùng đặc tả, known-answer hoặc invariant |
| Chép công thức vào test helper | Cùng lỗi logic có thể lặp ở hai nơi | Dùng cách tiếp cận độc lập, review model |
| Dùng chung thư viện đang kiểm | Cùng defect của dependency | Dùng test vector hoặc nguồn tham chiếu khác |
| Lưu snapshot từ output hiện tại | Có thể đóng băng defect | Review snapshot với oracle có thẩm quyền |
| Lấy threshold từ config đang kiểm | Config sai được test chấp nhận | Expected từ requirement/policy độc lập |
| So sánh chỉ response | Có thể bỏ sót state/side effect | Kiểm output, persisted state và event |
| Property lặp lại điều kiện code | Thuộc tính có thể cùng sai | Suy property từ specification/domain |
| Differential với hai wrapper cùng engine | Không thực sự độc lập | Xác minh nguồn và implementation khác nhau |
| Dùng expected thủ công không review | Con người cũng có thể tính sai | Peer review, bảng ví dụ và nguồn rõ |
| Tolerance quá rộng | Che defect thật | Derive tolerance từ yêu cầu và precision |
| Golden data lỗi thời | So với quy tắc cũ | Version hóa và xác nhận lại dữ liệu |
| Không ghi oracle source | Khó đánh giá test có căn cứ không | Thêm trường nguồn expected và owner |

## 17. Checklist đánh giá tính độc lập của expected result

- [ ] Test có test basis hoặc nguồn oracle rõ ràng?
- [ ] Expected được xác định từ đặc tả, quy tắc, dữ liệu chuẩn hoặc invariant độc lập?
- [ ] Không gọi lại chính function/algorithm đang kiểm để tính expected?
- [ ] Không chép nguyên thuật toán vào helper của test?
- [ ] Không dùng cùng dependency đang kiểm để tạo expected khi dependency là đối tượng test?
- [ ] Các hằng số và ngưỡng được xác nhận độc lập?
- [ ] Bảng expected có điểm biên và trường hợp đại diện?
- [ ] Reference model có cách tiếp cận khác và được review?
- [ ] Property/metamorphic relation có căn cứ trong domain?
- [ ] Differential implementations thực sự độc lập ở mức cần thiết?
- [ ] Golden data/snapshot có nguồn và phiên bản được duyệt?
- [ ] Tolerance, timezone, precision và randomness được quy định?
- [ ] Expected bao gồm state và side effect quan trọng?
- [ ] Có evidence để tái hiện và giải thích kết quả?
- [ ] Giới hạn common-mode hoặc phần chưa độc lập được ghi rõ?

---

**Ghi nhớ:** Một test chỉ có giá trị khi có căn cứ đáng tin để nói kết quả đúng là gì. Nếu expected được tạo bằng chính thuật toán đang kiểm thử, hoặc bằng một helper chép cùng logic, implementation và test có thể cùng sai mà vẫn pass. Hãy bắt đầu từ đặc tả và quy tắc đã duyệt; dùng ví dụ known-answer, dữ liệu chuẩn, reference model độc lập, invariant, property, metamorphic hoặc differential testing tùy bài toán. Review cả nguồn expected, độ chính xác, miền áp dụng và side effect. **Tính độc lập của oracle là một phần của chất lượng test case**, cần được ghi nhận và bảo trì như test code.
