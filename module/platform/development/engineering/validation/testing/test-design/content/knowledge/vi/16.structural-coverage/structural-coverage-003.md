# Branch coverage và kết quả của từng quyết định

Một chương trình có thể chạy qua nhiều dòng lệnh nhưng vẫn chưa kiểm tra hết các hướng xử lý mà mã nguồn có thể chọn. Một câu lệnh điều kiện thường có ít nhất hai kết quả: điều kiện đúng hoặc sai. Mỗi kết quả có thể dẫn đến một nhánh xử lý khác nhau. **Branch coverage (bao phủ nhánh)** đo xem các nhánh điều khiển trong phạm vi được kiểm thử đã được thực thi hay chưa.

Khi thiết kế test, cần xác định từng quyết định, liệt kê các kết quả có thể xảy ra và tạo dữ liệu để đi qua từng nhánh. Việc chạy một dòng lệnh hoặc gọi một hàm không tự chứng minh mọi nhánh của hàm đó đã được kiểm tra. Một test có thể đi qua nhánh đúng nhưng chưa bao giờ đi qua nhánh sai; một nhánh lồng nhau hoặc nhánh mặc định của switch cũng có thể bị bỏ sót.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, branch coverage là một tiêu chí kiểm thử cấu trúc giúp đánh giá các hướng điều khiển của chương trình. Nó bổ sung cho kiểm thử dựa trên yêu cầu, phân lớp tương đương, giá trị biên và bảng quyết định. Người thiết kế cần hiểu rõ kết quả của từng quyết định, chọn dữ liệu kích hoạt chúng, xác minh kết quả nghiệp vụ và đọc báo cáo coverage với đúng phạm vi.

## 1. Branch coverage là gì?

Branch coverage đo tỷ lệ các nhánh điều khiển đã được thực thi ít nhất một lần so với tổng số nhánh thuộc phạm vi đo.

Một nhánh là một hướng đi có thể được chọn tại điểm rẽ trong luồng điều khiển. Các điểm rẽ thường gặp gồm:

- Câu lệnh if / else.
- Câu lệnh switch / case / default.
- Toán tử điều kiện dạng ternary.
- Điều kiện của vòng lặp.
- Nhánh xử lý ngoại lệ như try / catch.
- Các điểm quyết định khác do ngôn ngữ hoặc công cụ đo coverage xác định.

Ví dụ:

~~~javascript
function shippingFee(orderTotal) {
  if (orderTotal >= 1000000) {
    return 0;
  }
  return 30000;
}
~~~

Quyết định là điều kiện orderTotal lớn hơn hoặc bằng 1.000.000. Nó có hai kết quả:

- Đúng: trả về phí giao hàng bằng 0.
- Sai: trả về phí giao hàng 30.000.

Nếu bộ test chỉ gọi hàm với orderTotal bằng 1.200.000, chương trình chỉ đi qua nhánh đúng. Dù hàm đã được gọi và dòng return đầu tiên đã chạy, nhánh sai vẫn chưa được kiểm tra.

Một test bổ sung với orderTotal bằng 500.000 sẽ đi qua nhánh sai. Khi cả hai kết quả đều được thực thi, quyết định này đạt branch coverage 100% theo mô hình hai nhánh của ví dụ.

### 1.1. Nhánh và kết quả của quyết định

**Decision (quyết định)** là một biểu thức điều kiện quyết định luồng chương trình sẽ đi theo hướng nào. **Decision outcome (kết quả quyết định)** là kết quả đánh giá của biểu thức, thường là true hoặc false.

Với một câu lệnh if đơn giản:

~~~text
if (condition)
  do A
else
  do B
~~~

Có hai kết quả:

| Decision ID | Điều kiện | Kết quả | Hướng xử lý |
|---|---|---|---|
| D1 | condition | True | do A |
| D1 | condition | False | do B |

Mỗi kết quả dẫn đến một nhánh. Vì vậy, với quyết định nhị phân đơn giản, kiểm tra cả true và false sẽ bao phủ hai nhánh của quyết định đó.

Một số tài liệu và công cụ dùng decision coverage và branch coverage gần như đồng nghĩa trong các trường hợp này. Tuy nhiên, cách đếm cụ thể có thể khác theo công cụ và cấu trúc điều khiển. Khi báo cáo, cần ghi rõ công cụ, loại coverage và cách xác định mẫu số.

### 1.2. Branch coverage khác line coverage

**Line coverage (bao phủ dòng lệnh)** đo các dòng mã có được thực thi hay không. **Branch coverage** đo các hướng điều khiển ở điểm rẽ.

Ví dụ:

~~~javascript
function getAccess(isActive) {
  if (isActive) {
    return "ALLOW";
  }
  return "DENY";
}
~~~

Một test với isActive = true có thể thực thi dòng if và dòng return ALLOW. Nhưng nó không thực thi dòng return DENY. Line coverage và branch coverage có thể cùng thấp hơn 100%.

Trong một số cấu trúc, một dòng có thể chứa nhiều nhánh hoặc nhiều biểu thức điều kiện. Vì vậy, line coverage cao không đồng nghĩa branch coverage cao.

### 1.3. Branch coverage trả lời câu hỏi nào?

Tiêu chí này giúp trả lời:

- Mỗi hướng xử lý tại điểm rẽ đã được thực thi chưa?
- Có nhánh false, default hoặc catch chưa có test không?
- Test suite có bỏ sót một nhánh xử lý lỗi không?
- Có nhánh nào trong phạm vi không thể đạt tới không?
- Sau khi sửa mã, nhánh mới hoặc nhánh thay đổi đã có test chưa?

Branch coverage không tự trả lời yêu cầu nghiệp vụ có đầy đủ hay không, dữ liệu có đúng hay không hoặc kết quả của nhánh có chính xác hay không. Các câu hỏi đó cần expected result và kỹ thuật test khác.

## 2. Liệt kê kết quả của từng quyết định

Để thiết kế test, hãy tìm các điểm rẽ trong mã hoặc mô hình luồng điều khiển và ghi từng kết quả có thể xảy ra. Mỗi kết quả cần gắn với điều kiện kích hoạt và hành vi mong đợi.

### 2.1. Bắt đầu từ điều kiện và nhánh

Đọc mã hoặc đặc tả kỹ thuật trong phạm vi test, xác định:

1. Điểm nào làm chương trình chọn giữa nhiều hướng xử lý?
2. Biểu thức nào quyết định hướng đó?
3. Có bao nhiêu kết quả hoặc nhánh có thể xảy ra?
4. Mỗi nhánh thực hiện hành động gì?
5. Dữ liệu nào có thể kích hoạt nhánh?
6. Kết quả nào cần xác minh?

Ví dụ:

~~~javascript
function calculateDiscount(customer, total) {
  if (customer.isActive && total >= 500000) {
    return total * 0.1;
  }
  return 0;
}
~~~

Quyết định D1 có biểu thức kết hợp hai điều kiện:

- customer.isActive.
- total lớn hơn hoặc bằng 500.000.

Kết quả true dẫn đến giảm giá; false dẫn đến không giảm giá. Để bao phủ hai kết quả của quyết định, cần ít nhất một test làm biểu thức tổng thể true và một test làm biểu thức tổng thể false.

Tuy nhiên, hai điều kiện thành phần có thể tương tác. Branch coverage của quyết định tổng thể không bảo đảm từng điều kiện thành phần đã nhận cả true và false. Nội dung này được phân tích riêng ở phần sau.

### 2.2. Tạo danh sách Decision ID

Với hàm có nhiều điểm rẽ, gán ID ổn định cho từng quyết định:

| Decision ID | Vị trí / mô tả | Kết quả có thể có |
|---|---|---|
| D1 | Kiểm tra tài khoản đang hoạt động | True, False |
| D2 | Kiểm tra đơn đủ điều kiện miễn phí giao hàng | True, False |
| D3 | Kiểm tra phương thức thanh toán | CARD, BANK_TRANSFER, CASH, default |
| D4 | Kiểm tra số lần thử còn trong giới hạn | True, False |

ID giúp liên kết quyết định với test case, báo cáo coverage và yêu cầu. Nếu mã nguồn thay đổi vị trí dòng, Decision ID có thể vẫn được giữ ổn định trong tài liệu test nếu ý nghĩa quyết định không đổi.

### 2.3. Ghi rõ hành vi của từng kết quả

Không dừng ở nhãn true hoặc false. Hãy ghi hành vi quan sát được:

| Decision ID | Kết quả | Hành vi mong đợi |
|---|---|---|
| D1 | True | Cho phép người dùng tiếp tục |
| D1 | False | Từ chối và trả lỗi tài khoản không hoạt động |
| D2 | True | Áp dụng phí giao hàng bằng 0 |
| D2 | False | Tính phí theo khu vực |
| D3 | CARD | Tạo luồng thanh toán thẻ |
| D3 | BANK_TRANSFER | Tạo hướng dẫn chuyển khoản |
| D3 | CASH | Tạo yêu cầu thu tiền khi giao |
| D3 | default | Từ chối phương thức không hỗ trợ |

Expected result cần bao gồm trạng thái dữ liệu và tác dụng phụ quan trọng. Một nhánh từ chối có thể trả đúng mã lỗi nhưng vẫn ghi dữ liệu sai; chỉ kiểm tra response là chưa đủ.

## 3. Tính branch coverage

Công thức cơ bản:

\[
\text{Branch coverage} =
\frac{\text{Số nhánh đã thực thi}}
{\text{Tổng số nhánh trong phạm vi}}
\times 100\%
\]

Ví dụ, một module có 20 nhánh được công cụ đưa vào phạm vi. Bộ test thực thi được 16 nhánh:

\[
\frac{16}{20}\times 100\% = 80\%
\]

Kết quả 80% có nghĩa là 16 trong 20 nhánh đã được thực thi ít nhất một lần theo cách đếm của công cụ. Bốn nhánh còn lại cần được xem xét: chúng là nhánh hợp lệ chưa có test, nhánh không thể đạt tới hay nhánh được loại khỏi phạm vi có lý do.

### 3.1. Đếm nhánh theo quyết định

Với các quyết định nhị phân, có thể lập bảng:

| Decision ID | True branch | False branch | Tổng nhánh |
|---|---:|---:|---:|
| D1 | Đã chạy | Đã chạy | 2/2 |
| D2 | Đã chạy | Chưa chạy | 1/2 |
| D3 | Chưa chạy | Đã chạy | 1/2 |
| **Tổng** | **2 nhánh true** | **2 nhánh false** | **4/6** |

Trong ví dụ này, có sáu nhánh và bốn nhánh đã chạy:

\[
\frac{4}{6}\times 100\% \approx 66{,}7\%
\]

Không nên chỉ ghi tỷ lệ tổng. Danh sách nhánh chưa chạy cho biết cần bổ sung test nào và tại sao.

### 3.2. Mẫu số phải được xác định rõ

Mẫu số phụ thuộc vào:

- Ngôn ngữ lập trình.
- Cấu trúc điều khiển.
- Công cụ instrument và cách công cụ đếm.
- Mã nguồn được đưa vào phạm vi.
- Quy tắc loại trừ mã sinh tự động hoặc thư viện bên ngoài.
- Các nhánh được xác định là không thể đạt tới.

Hai báo cáo có cùng số phần trăm nhưng khác phạm vi hoặc cách đếm không thể so sánh trực tiếp. Cần lưu phiên bản mã, cấu hình coverage và danh sách file được đo.

### 3.3. Nhánh chưa chạy không đồng nghĩa nhánh không thể chạy

Một nhánh chưa được thực thi có thể là:

- Nhánh hợp lệ nhưng test suite chưa có dữ liệu kích hoạt.
- Nhánh lỗi hiếm gặp cần mô phỏng dependency.
- Nhánh phụ thuộc cấu hình hoặc feature flag.
- Nhánh chỉ xuất hiện trong một trạng thái cụ thể.
- Nhánh không thể đạt tới do điều kiện mâu thuẫn hoặc mã chết.
- Nhánh nằm ngoài phạm vi đã thống nhất.

Chỉ sau khi phân tích nguyên nhân mới quyết định bổ sung test, sửa mã hoặc ghi nhận loại trừ. Không loại nhánh chỉ để tăng tỷ lệ coverage.

## 4. Ví dụ if / else và cách tạo test

Xét chức năng áp dụng giảm giá:

~~~javascript
function getDiscount(isMember, orderTotal) {
  if (isMember && orderTotal >= 500000) {
    return 50000;
  } else {
    return 0;
  }
}
~~~

Quyết định D1 có hai nhánh:

- True: khách hàng là thành viên và đơn đạt ngưỡng; giảm 50.000.
- False: ít nhất một điều kiện không thỏa; không giảm.

Test case:

| Test ID | isMember | orderTotal | Kết quả quyết định | Expected result |
|---|---|---:|---|---|
| TC-01 | true | 600.000 | True | Giảm 50.000 |
| TC-02 | false | 600.000 | False | Không giảm |

Hai test đã thực thi cả nhánh true và false của quyết định. Tuy nhiên, chúng chưa chứng minh điều kiện orderTotal >= 500.000 đã được kiểm tra cả hai phía. Cả hai test đều dùng số tiền lớn hơn ngưỡng.

Bổ sung test TC-03 với isMember = true và orderTotal = 400.000 sẽ kiểm tra thêm tình huống điều kiện số tiền không đạt. Nếu cần xác minh ngưỡng, bổ sung 499.999, 500.000 và 500.001 theo BVA.

### 4.1. Không dùng một test false thay cho mọi nhánh nghiệp vụ

Trong ví dụ trên, nhánh false có thể xảy ra vì:

- Người dùng không phải thành viên.
- Tổng tiền dưới ngưỡng.
- Cả hai điều kiện đều không thỏa.

Nếu mỗi nguyên nhân có mã lỗi, thông báo hoặc tác dụng phụ khác nhau, biểu thức cần được tách thành các quyết định hoặc bảng quyết định tương ứng. Một test false duy nhất không đủ kiểm tra tất cả quy tắc nghiệp vụ.

### 4.2. Ghi lại cả nhánh và nguyên nhân

| Test ID | Nhánh | Nguyên nhân kích hoạt | Mục tiêu bổ sung |
|---|---|---|---|
| TC-01 | True | Thành viên, đơn đủ ngưỡng | Kiểm tra giảm giá |
| TC-02 | False | Không phải thành viên | Kiểm tra điều kiện thành viên |
| TC-03 | False | Đơn dưới ngưỡng | Kiểm tra ngưỡng |
| TC-04 | False | Không thành viên và dưới ngưỡng | Kiểm tra tổ hợp nếu có quy tắc riêng |

TC-02 và TC-03 cùng đi qua nhánh false, nhưng chúng kiểm tra các nguyên nhân khác nhau. Branch coverage không đếm chúng thành hai nhánh false; chúng có giá trị bổ sung cho condition coverage và kiểm thử quy tắc nghiệp vụ.

## 5. Quyết định lồng nhau

Một quyết định có thể nằm bên trong nhánh của quyết định khác. Khi đó, phải kiểm tra kết quả của từng quyết định riêng biệt.

Ví dụ:

~~~javascript
function approveRefund(order, request) {
  if (order.isDelivered) {
    if (request.daysSinceDelivery <= 7) {
      return "AUTO_APPROVED";
    } else {
      return "MANUAL_REVIEW";
    }
  } else {
    return "REJECTED";
  }
}
~~~

Có hai quyết định:

- D1: đơn đã giao chưa?
- D2: số ngày từ khi giao có không quá 7 ngày không? D2 chỉ được đánh giá khi D1 true.

Các nhánh:

| Decision ID | Kết quả | Hành vi |
|---|---|---|
| D1 | True | Tiếp tục kiểm tra D2 |
| D1 | False | Từ chối hoàn tiền |
| D2 | True | Tự động phê duyệt |
| D2 | False | Chuyển kiểm tra thủ công |

Test case:

| Test ID | isDelivered | daysSinceDelivery | Nhánh được đi qua | Expected result |
|---|---|---:|---|---|
| TC-REF-01 | false | 3 | D1 False | REJECTED |
| TC-REF-02 | true | 5 | D1 True, D2 True | AUTO_APPROVED |
| TC-REF-03 | true | 10 | D1 True, D2 False | MANUAL_REVIEW |

Ba test này bao phủ bốn nhánh của hai quyết định. Test TC-REF-01 không đi tới D2 vì điều kiện ngoài không đạt. Không được tính D2 là đã được kiểm tra chỉ vì test đã gọi hàm.

### 5.1. Kiểm tra nhánh trong nhánh

Khi review báo cáo, hãy xem nhánh nào thuộc quyết định lồng nhau. Nếu nhánh D2 chưa chạy, cần tạo dữ liệu thỏa D1 trước rồi mới thay đổi điều kiện D2.

Một lỗi thường gặp là cố kiểm tra nhánh bên trong bằng dữ liệu khiến chương trình không thể đi tới điểm quyết định đó. Ví dụ, đặt isDelivered = false và daysSinceDelivery = 10 không kiểm tra nhánh D2 false, vì D2 chưa được đánh giá.

### 5.2. Chuỗi điều kiện có nhiều tầng

Với nhiều tầng if lồng nhau, có thể tạo bảng:

| Decision ID | Tiền điều kiện để tới quyết định | Kết quả cần bao phủ |
|---|---|---|
| D1 | Không yêu cầu | True, False |
| D2 | D1 = True | True, False |
| D3 | D1 = True và D2 = True | True, False |

Bảng này giúp xác định thứ tự chuẩn bị dữ liệu. Quyết định sâu hơn chỉ có thể được kiểm tra khi các điều kiện dẫn đường trước đó thỏa mãn.

## 6. Switch, case và nhánh mặc định

Câu lệnh switch thường có nhiều hướng xử lý. Mỗi case có thể là một nhánh, còn default xử lý giá trị không khớp với các case đã khai báo.

Ví dụ:

~~~javascript
function paymentInstruction(method) {
  switch (method) {
    case "CARD":
      return "PAY_BY_CARD";
    case "BANK_TRANSFER":
      return "TRANSFER_DETAILS";
    case "CASH":
      return "PAY_ON_DELIVERY";
    default:
      return "UNSUPPORTED_METHOD";
  }
}
~~~

Các kết quả:

| Decision ID | Giá trị | Nhánh | Expected result |
|---|---|---|---|
| D-PAY | CARD | case CARD | PAY_BY_CARD |
| D-PAY | BANK_TRANSFER | case BANK_TRANSFER | TRANSFER_DETAILS |
| D-PAY | CASH | case CASH | PAY_ON_DELIVERY |
| D-PAY | Giá trị khác hoặc không hỗ trợ | default | UNSUPPORTED_METHOD |

Để bao phủ tất cả nhánh, cần test từng case và default nếu default thuộc phạm vi. Chỉ test CARD, BANK_TRANSFER và CASH mà không gửi giá trị không hỗ trợ sẽ bỏ sót default.

### 6.1. Fall-through và nhiều case dùng chung hành động

Một số ngôn ngữ cho phép nhiều case cùng rơi vào một khối xử lý hoặc fall-through. Cần đọc đúng cấu trúc mã để xác định nhánh được đo.

~~~javascript
switch (role) {
  case "OWNER":
  case "ADMIN":
    return "FULL_ACCESS";
  case "VIEWER":
    return "READ_ONLY";
  default:
    return "DENIED";
}
~~~

OWNER và ADMIN cùng dẫn đến FULL_ACCESS nhưng vẫn là hai giá trị đầu vào khác nhau. Nếu yêu cầu có quy tắc quyền riêng cho từng vai trò, cần test cả hai. Nếu mục tiêu chỉ là branch coverage theo cấu trúc switch, cách công cụ đếm các case gộp cần được kiểm tra trong báo cáo.

### 6.2. Giá trị null, rỗng và không hỗ trợ

Default có thể nhận nhiều loại đầu vào:

- Chuỗi hợp lệ nhưng không nằm trong danh sách.
- Null.
- Chuỗi rỗng.
- Giá trị có kiểu dữ liệu sai.
- Giá trị không được gửi.

Không mặc định các trường hợp này giống nhau. Nếu validation xảy ra trước switch, một số đầu vào có thể bị từ chối ở nhánh khác. Hãy xác định lớp đầu vào và điểm rẽ thực sự được kiểm tra.

## 7. Vòng lặp và kết quả điều kiện lặp

Điều kiện vòng lặp thường có hai hướng: tiếp tục lặp hoặc thoát vòng lặp. Branch coverage cần kiểm tra cả hai kết quả khi chúng thuộc phạm vi.

Ví dụ:

~~~javascript
function findFirstEligible(items) {
  for (const item of items) {
    if (item.isEligible) {
      return item;
    }
  }
  return null;
}
~~~

Có các quyết định:

- Điều kiện vòng lặp: còn phần tử để xử lý hay đã hết?
- Điều kiện if: phần tử hiện tại có đủ điều kiện hay không?

Test có thể gồm:

| Test ID | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| TC-LOOP-01 | Danh sách rỗng | Vòng lặp không chạy; trả null |
| TC-LOOP-02 | Phần tử đầu đủ điều kiện | Nhánh if true; trả phần tử đầu |
| TC-LOOP-03 | Phần tử đầu không đủ, phần tử sau đủ | If false rồi true; trả phần tử phù hợp |
| TC-LOOP-04 | Tất cả phần tử không đủ | If false cho mọi phần tử; vòng lặp kết thúc tự nhiên |

Một số công cụ đo branch coverage có thể tính điều kiện thoát vòng lặp riêng; cách đếm phụ thuộc instrumentation. Với vòng lặp, test danh sách rỗng, một phần tử, nhiều phần tử và không có phần tử phù hợp giúp kiểm tra các hành vi quan trọng.

### 7.1. Branch coverage không chứng minh số lần lặp đúng

Một test có thể đi qua nhánh tiếp tục và nhánh thoát nhưng chưa kiểm tra giới hạn số lần lặp hoặc lỗi off-by-one. Nếu vòng lặp có giới hạn N, cần BVA với N-1, N và N+1 hoặc các giá trị phù hợp với quy tắc.

### 7.2. Break và continue

Các câu lệnh break và continue làm thay đổi đường đi trong vòng lặp. Cần xác minh:

- Điều kiện nào kích hoạt break.
- Điều kiện nào kích hoạt continue.
- Có phần tử nào bị bỏ qua không đúng không.
- Vòng lặp có xử lý phần tử cuối cùng không.
- Kết quả sau vòng lặp có đúng khi break sớm không.

Nếu công cụ không biểu diễn các điểm này thành nhánh riêng, vẫn nên kiểm thử hành vi bằng test case dựa trên yêu cầu.

## 8. Điều kiện kết hợp và giới hạn của branch coverage

Một biểu thức quyết định có thể gồm nhiều điều kiện thành phần. Branch coverage thường chỉ yêu cầu kết quả tổng thể true và false của biểu thức được thực thi. Nó không nhất thiết yêu cầu từng điều kiện thành phần nhận cả true và false.

Ví dụ:

~~~javascript
function canApprove(isManager, hasBudget) {
  if (isManager && hasBudget) {
    return true;
  }
  return false;
}
~~~

Có hai điều kiện:

- A: isManager.
- B: hasBudget.

Hai test:

| Test | A | B | Kết quả biểu thức |
|---|---|---|---|
| TC-01 | True | True | True |
| TC-02 | False | True | False |

Hai kết quả tổng thể true và false đều xuất hiện, nên quyết định có thể đạt branch coverage 100%. Nhưng B chỉ nhận true; chưa có test nào kiểm tra B = false.

Đây là lý do cần phân biệt branch coverage với condition coverage.

### 8.1. Condition coverage

Condition coverage đo xem từng điều kiện thành phần đã được đánh giá cả true và false hay chưa.

Với ví dụ A && B, một bộ test condition coverage có thể gồm:

| Test | A | B | Kết quả tổng thể |
|---|---|---|---|
| TC-01 | True | True | True |
| TC-02 | False | True | False |
| TC-03 | True | False | False |

- A nhận true ở TC-01 và TC-03; false ở TC-02.
- B nhận true ở TC-01 và TC-02; false ở TC-03.
- Quyết định tổng thể có true và false.

Bộ test này đạt cả branch coverage và condition coverage cho biểu thức minh họa.

### 8.2. Modified Condition/Decision Coverage (MC/DC)

MC/DC yêu cầu chứng minh mỗi điều kiện thành phần có thể độc lập làm thay đổi kết quả của quyết định, trong khi các điều kiện khác được giữ phù hợp.

Với A && B, có thể dùng:

| Test | A | B | Kết quả |
|---|---|---|---|
| TC-01 | True | True | True |
| TC-02 | False | True | False |
| TC-03 | True | False | False |

So sánh TC-01 với TC-02: chỉ A đổi, kết quả đổi từ true sang false; điều này cho thấy A có ảnh hưởng độc lập.

So sánh TC-01 với TC-03: chỉ B đổi, kết quả đổi từ true sang false; điều này cho thấy B có ảnh hưởng độc lập.

MC/DC thường được yêu cầu trong một số miền có yêu cầu an toàn nghiêm ngặt. Với sản phẩm thông thường, có thể dùng nó khi rủi ro hoặc quy định yêu cầu mức chứng minh cao hơn. Không nên tuyên bố đạt MC/DC chỉ vì branch coverage đạt 100%.

### 8.3. Short-circuit evaluation

Trong các biểu thức && và ||, ngôn ngữ thường đánh giá theo short-circuit:

- Với A && B, nếu A false thì B có thể không được đánh giá.
- Với A || B, nếu A true thì B có thể không được đánh giá.

Điều này ảnh hưởng đến cách công cụ ghi nhận condition coverage và cách thiết kế dữ liệu. Nếu cần kiểm tra B, phải tạo test khiến chương trình đi tới B.

Ví dụ với A && B, test A=false không đánh giá B trong ngôn ngữ có short-circuit. Test muốn kiểm tra B=false cần đặt A=true để biểu thức đánh giá B.

## 9. Branch coverage và các tiêu chí cấu trúc khác

Branch coverage là một trong nhiều tiêu chí structural coverage. Mỗi tiêu chí đo một khía cạnh khác nhau.

| Tiêu chí | Đo lường | Giới hạn chính |
|---|---|---|
| Statement coverage | Câu lệnh đã thực thi | Không chứng minh mọi hướng điều khiển |
| Line coverage | Dòng mã đã thực thi | Một dòng có thể chứa nhiều nhánh |
| Branch coverage | Nhánh điều khiển đã thực thi | Không bảo đảm từng điều kiện thành phần độc lập |
| Decision coverage | Kết quả của mỗi quyết định | Có thể được công cụ xem tương đương branch coverage |
| Condition coverage | Mỗi điều kiện thành phần true và false | Không luôn bảo đảm kết quả tổng thể của quyết định |
| MC/DC | Mỗi điều kiện độc lập làm thay đổi quyết định | Cần thiết kế cặp test có kiểm soát |
| Path coverage | Các đường đi trong đồ thị điều khiển | Có thể tăng vô hạn khi có vòng lặp |

Không có một chỉ số nào thay thế hoàn toàn các chỉ số còn lại. Hãy chọn tiêu chí theo mục tiêu, rủi ro, tiêu chuẩn áp dụng và khả năng của công cụ.

### 9.1. Branch coverage và path coverage

Một chương trình có nhiều nhánh có thể tạo ra rất nhiều đường đi kết hợp. Branch coverage yêu cầu từng nhánh được đi qua ít nhất một lần; path coverage yêu cầu kiểm tra các chuỗi đường đi.

Ví dụ, hai quyết định nhị phân nối tiếp có tối đa bốn tổ hợp kết quả:

| D1 | D2 | Đường đi |
|---|---|---|
| True | True | P1 |
| True | False | P2 |
| False | True | P3 |
| False | False | P4 |

Nếu D2 chỉ được đánh giá khi D1 true, P3 không khả thi. Branch coverage có thể đạt mà không cần chạy mọi tổ hợp lý thuyết. Path coverage cần định nghĩa đường đi khả thi và giới hạn vòng lặp.

### 9.2. Branch coverage không phải decision table coverage

Decision table mô tả tổ hợp điều kiện nghiệp vụ và hành động tương ứng. Branch coverage đo hướng điều khiển trong mã nguồn. Một bảng quyết định có thể có nhiều quy tắc nhưng được cài đặt bằng một số nhánh khác; ngược lại, một nhánh mã có thể chứa nhiều quy tắc nghiệp vụ.

Cần liên kết Rule ID với Decision ID và Test Case ID khi có thể, nhưng không được coi hai loại coverage là một.

## 10. Thiết kế test case cho từng nhánh

Mỗi test case nên chỉ rõ nhánh cần đi qua, dữ liệu kích hoạt, trạng thái ban đầu và kết quả mong đợi. Dữ liệu cần được chọn sao cho test thật sự đi đến quyết định đang kiểm tra.

### 10.1. Các trường cần có

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã test duy nhất |
| Decision ID | Quyết định trong mã hoặc mô hình |
| Branch ID | Nhánh true, false, case hoặc default |
| Requirement / Rule ID | Yêu cầu nghiệp vụ liên quan |
| Preconditions | Trạng thái và quyền ban đầu |
| Input data | Dữ liệu cụ thể kích hoạt nhánh |
| Action | Hành động thực hiện |
| Expected outcome | Kết quả của quyết định |
| Expected behavior | Hành vi nghiệp vụ của nhánh |
| Side effects | Dữ liệu, sự kiện hoặc tác dụng phụ |
| Evidence | Coverage report, response, log hoặc dữ liệu |
| Cleanup | Cách khôi phục trạng thái |

### 10.2. Ví dụ test cho quyết định quyền truy cập

Mã minh họa:

~~~javascript
function canViewReport(user, report) {
  if (!user.isActive) {
    return false;
  }

  if (user.tenantId !== report.tenantId) {
    return false;
  }

  if (user.role === "ADMIN" || report.ownerId === user.id) {
    return true;
  }

  return false;
}
~~~

Các quyết định:

- D1: người dùng có đang hoạt động?
- D2: tenant của người dùng có khớp tenant của báo cáo?
- D3: người dùng là ADMIN hoặc chủ sở hữu báo cáo?

Bảng test:

| Test ID | User active | Tenant match | Admin hoặc owner | Nhánh mong đợi |
|---|---|---|---|---|
| TC-ACL-01 | False | Bất kỳ | Bất kỳ | D1 False |
| TC-ACL-02 | True | False | Bất kỳ | D1 True, D2 False |
| TC-ACL-03 | True | True | True | D1 True, D2 True, D3 True |
| TC-ACL-04 | True | True | False | D1 True, D2 True, D3 False |

Expected result cần xác minh thêm:

- TC-ACL-01 và TC-ACL-02 không trả nội dung báo cáo.
- TC-ACL-03 trả đúng báo cáo thuộc tenant.
- TC-ACL-04 từ chối quyền xem.
- Không có dữ liệu từ tenant khác bị lộ trong response hoặc log.
- Các lần từ chối được ghi audit theo chính sách.

Đây là ví dụ có các điều kiện nghiệp vụ và nhánh cấu trúc rõ ràng. Cần bổ sung test condition coverage hoặc MC/DC cho biểu thức D3 nếu mục tiêu yêu cầu.

### 10.3. Test nhánh lỗi và ngoại lệ

Ví dụ:

~~~javascript
async function loadProfile(id) {
  try {
    return await profileService.get(id);
  } catch (error) {
    if (error.code === "NOT_FOUND") {
      return null;
    }
    throw error;
  }
}
~~~

Các hướng xử lý:

- Lấy hồ sơ thành công.
- Dependency trả NOT_FOUND, hàm trả null.
- Dependency trả lỗi khác, hàm ném lại lỗi.

Test cần mô phỏng từng phản hồi của dependency. Không nên chỉ gọi với ID tồn tại rồi kết luận nhánh catch đã được bao phủ.

## 11. Nhánh ngoại lệ, lỗi và xử lý dự phòng

Nhánh lỗi thường ít xảy ra trong môi trường bình thường nhưng có thể có tác động lớn. Cần thiết kế cách kích hoạt có kiểm soát.

### 11.1. Try / catch

Với try/catch, các trường hợp có thể gồm:

- Không phát sinh exception.
- Phát sinh loại exception được xử lý.
- Phát sinh loại exception khác và được ném tiếp.
- Lỗi xảy ra trước hoặc sau một tác dụng phụ.
- Cleanup hoặc finally vẫn phải chạy.

Cách đếm catch branch tùy công cụ và ngôn ngữ. Hãy đọc báo cáo để biết catch block có được đo thành nhánh riêng hay không.

### 11.2. Fallback khi dependency không sẵn sàng

Ví dụ, ứng dụng đọc cache trước, nếu cache lỗi thì đọc nguồn chính:

~~~javascript
async function getProduct(id) {
  try {
    const cached = await cache.get(id);
    if (cached) {
      return cached;
    }
  } catch (error) {
    // Continue to primary source.
  }

  return productRepository.findById(id);
}
~~~

Các tình huống cần test:

- Cache hit.
- Cache miss.
- Cache timeout hoặc lỗi.
- Repository trả dữ liệu.
- Repository không tìm thấy dữ liệu.
- Cả cache và repository đều lỗi.

Nếu fallback được thiết kế để tăng khả năng sẵn sàng, không kiểm tra nhánh fallback có thể bỏ sót một lỗi vận hành quan trọng.

### 11.3. Không tạo lỗi giả không đúng điểm

Để kiểm tra catch branch, cần tạo lỗi ở dependency hoặc điểm thực thi đúng. Nếu test chỉ gửi input không hợp lệ và bị validation từ chối trước khi gọi dependency, nhánh catch không được đi qua.

Ghi rõ điểm fault injection, loại lỗi, thời điểm lỗi và trạng thái hệ thống trước khi mô phỏng.

## 12. Nhánh không thể đạt tới và mã chết

Một nhánh có thể không được thực thi vì:

- Điều kiện luôn false theo ràng buộc dữ liệu.
- Mã phía trước đã return hoặc throw.
- Trạng thái cần thiết không thể được tạo.
- Cấu hình hiện tại không bật chức năng.
- Mã chết còn sót sau thay đổi.
- Test setup không tạo đúng tiền điều kiện.

Không nên ngay lập tức loại nhánh khỏi báo cáo. Cần xác minh nguyên nhân.

### 12.1. Phân tích nhánh chưa bao phủ

Với từng nhánh chưa chạy:

1. Xác định Decision ID và Branch ID.
2. Đọc điều kiện và các điều kiện dẫn tới điểm rẽ.
3. Xác định dữ liệu có thể làm nhánh được chọn không.
4. Kiểm tra dependency, feature flag và trạng thái nền.
5. Nếu nhánh hợp lệ, tạo test hoặc mô phỏng dependency phù hợp.
6. Nếu không thể đạt tới theo thiết kế, ghi bằng chứng và đề xuất xử lý mã hoặc cấu hình.
7. Nếu loại khỏi phạm vi, ghi lý do, người phê duyệt và phạm vi loại trừ.

### 12.2. Không dùng exclude để làm đẹp coverage

Loại trừ file hoặc nhánh khỏi coverage có thể cần thiết cho mã sinh tự động, mã framework hoặc đoạn không thuộc phạm vi. Tuy nhiên, mọi exclusion phải có lý do.

Không loại nhánh nghiệp vụ khó kiểm thử chỉ vì thiếu thời gian hoặc dependency. Nếu không thể test, báo cáo cần nêu rõ rủi ro còn lại.

## 13. Đọc báo cáo branch coverage và chọn test bổ sung

Báo cáo coverage thường hiển thị tỷ lệ tổng, file, hàm, dòng và nhánh. Hãy dùng báo cáo chi tiết để tìm chính xác nhánh chưa chạy.

### 13.1. Các thông tin cần lưu

- Phiên bản commit hoặc build.
- Công cụ và phiên bản công cụ.
- File hoặc package thuộc phạm vi.
- Tổng số nhánh được đo.
- Số nhánh đã thực thi.
- Nhánh chưa thực thi.
- Nhánh được loại trừ và lý do.
- Test case đã kích hoạt từng nhánh.
- Trạng thái pass/fail của test.
- Các giới hạn do runtime hoặc instrumentation.

### 13.2. Phân biệt branch executed và test passed

Một nhánh có thể được thực thi trong một test thất bại. Coverage có thể ghi nhận nhánh đó đã chạy, nhưng assertion cho thấy kết quả sai.

Vì vậy, cần theo dõi ít nhất hai thông tin:

- Nhánh đã được thực thi chưa?
- Test xác minh hành vi của nhánh có pass không?

Một nhánh được chạy nhưng test fail không phải là bằng chứng hệ thống hoạt động đúng. Coverage đo việc thực thi cấu trúc, còn kết quả test đo hành vi so với expected result.

### 13.3. Tạo test từ nhánh chưa bao phủ

Ví dụ báo cáo:

| File | Decision ID | Branch chưa chạy | Nguyên nhân dự kiến | Test bổ sung |
|---|---|---|---|---|
| discount.js | D1 | False | Chưa có đơn dưới ngưỡng | TC-DISC-02 |
| payment.js | D3 | default | Chưa thử phương thức lạ | TC-PAY-04 |
| profile.js | D2 | catch | Dependency chưa được mô phỏng lỗi | TC-PROF-05 |
| order.js | D4 | False | Chưa có đơn hết hạn | TC-ORD-08 |

Sau khi bổ sung, chạy lại test và xác minh nhánh đã được ghi nhận. Không suy ra coverage từ tên test hoặc kế hoạch test; cần bằng chứng thực thi từ công cụ.

## 14. Quy trình thiết kế test dựa trên branch coverage

Có thể áp dụng quy trình sau để biến nhánh mã thành test case có expected result.

### Bước 1: Chốt phạm vi mã và mục tiêu

Xác định module, chức năng, build và phạm vi coverage cần đo. Liên kết chức năng với yêu cầu hoặc quy tắc nghiệp vụ.

### Bước 2: Nhận diện các quyết định

Đọc mã nguồn hoặc đồ thị điều khiển. Liệt kê if, switch, vòng lặp, ternary, catch và các điểm rẽ được công cụ đo.

### Bước 3: Liệt kê kết quả của từng quyết định

Ghi true/false, từng case/default hoặc hướng xử lý tương ứng. Với quyết định lồng nhau, ghi tiền điều kiện để tới quyết định bên trong.

### Bước 4: Tạo dữ liệu kích hoạt từng nhánh

Chọn đầu vào, trạng thái, quyền và phản hồi dependency để chương trình thực sự đi theo nhánh cần kiểm tra. Không để setup bỏ qua điểm rẽ.

### Bước 5: Xác định expected result

Ghi phản hồi, trạng thái, dữ liệu, tác dụng phụ và lỗi mong đợi. Liên kết với Requirement ID hoặc Rule ID.

### Bước 6: Thực thi và thu thập coverage

Chạy test trong cấu hình đã thống nhất. Lưu báo cáo chi tiết và xác định nhánh chưa được thực thi.

### Bước 7: Phân tích khoảng trống

Phân loại nhánh chưa chạy thành thiếu test, dependency chưa được mô phỏng, cấu hình chưa bật, mã không thể đạt tới hoặc ngoài phạm vi.

### Bước 8: Bổ sung và kiểm tra lại

Tạo test có mục tiêu, chạy lại suite và xác minh branch coverage. Chạy các test liên quan để bảo đảm thay đổi không làm hỏng hành vi đã được xác minh.

### Bước 9: Báo cáo cùng giới hạn

Ghi tỷ lệ, mẫu số, nhánh chưa chạy, exclusions và các tiêu chí bổ sung như condition coverage hoặc MC/DC nếu có.

## 15. Ví dụ tổng hợp: kiểm tra quyết định miễn phí giao hàng

Giả sử quy tắc nghiệp vụ:

- Đơn phải thuộc khách hàng đang hoạt động.
- Đơn từ 1.000.000 đồng trở lên được miễn phí giao hàng.
- Đơn dưới ngưỡng chịu phí theo khu vực.
- Đơn không thuộc khu vực phục vụ bị từ chối.

Mã minh họa:

~~~javascript
function getShippingResult(customer, order) {
  if (!customer.isActive) {
    return "CUSTOMER_BLOCKED";
  }

  if (!order.isServiceable) {
    return "OUT_OF_SERVICE_AREA";
  }

  if (order.total >= 1000000) {
    return "FREE";
  }

  return order.region === "INNER_CITY" ? "FEE_30000" : "FEE_50000";
}
~~~

Các quyết định:

| Decision ID | Điều kiện | Kết quả |
|---|---|---|
| D1 | customer.isActive | True, False |
| D2 | order.isServiceable | True, False |
| D3 | order.total >= 1.000.000 | True, False |
| D4 | order.region = INNER_CITY | True, False |

Test case:

| Test ID | Active | Serviceable | Total | Region | Kết quả mong đợi |
|---|---|---|---:|---|---|
| TC-SHIP-01 | False | True | 1.200.000 | INNER_CITY | CUSTOMER_BLOCKED |
| TC-SHIP-02 | True | False | 1.200.000 | INNER_CITY | OUT_OF_SERVICE_AREA |
| TC-SHIP-03 | True | True | 1.200.000 | INNER_CITY | FREE |
| TC-SHIP-04 | True | True | 800.000 | INNER_CITY | FEE_30000 |
| TC-SHIP-05 | True | True | 800.000 | OUTER_CITY | FEE_50000 |

Năm test trên đi qua cả hai kết quả của D1, D2, D3 và D4 theo luồng có thể đạt tới. D4 chỉ được đánh giá khi D1, D2 cho phép tiếp tục và D3 false.

### 15.1. Bổ sung kiểm thử giá trị biên

Với ngưỡng 1.000.000 đồng, bổ sung:

- 999.999 đồng: tính phí theo khu vực.
- 1.000.000 đồng: miễn phí.
- 1.000.001 đồng: miễn phí.

Các test biên xác minh điều kiện ngưỡng và expected result. Chúng có thể đi qua các nhánh đã được branch coverage ghi nhận, nhưng vẫn cần thiết để kiểm tra chính xác điểm chuyển.

### 15.2. Bổ sung kiểm thử kết quả và tác dụng phụ

Với nhánh CUSTOMER_BLOCKED và OUT_OF_SERVICE_AREA, xác minh:

- Không tạo shipment.
- Không giữ hoặc phân bổ tồn kho ngoài quy tắc.
- Không thu phí giao hàng.
- Không phát sự kiện yêu cầu vận chuyển.
- Phản hồi không tiết lộ dữ liệu ngoài phạm vi.

Với nhánh FREE, xác minh phí giao hàng bằng 0 được lưu đúng và tổng tiền đơn được tính lại. Với hai nhánh tính phí, xác minh phí theo đúng khu vực và quy tắc tính tổng.

Branch coverage chỉ cho biết nhánh đã chạy; các assertion này mới kiểm tra hành vi của nhánh.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng line coverage 100% đồng nghĩa branch coverage 100% | Bỏ sót hướng true/false hoặc default | Đọc báo cáo nhánh riêng |
| Chỉ kiểm tra nhánh true | Bỏ sót xử lý từ chối hoặc fallback | Tạo test cho mọi kết quả của quyết định |
| Chỉ dùng một test false cho nhiều nguyên nhân | Bỏ sót quy tắc và thông báo khác nhau | Tách test theo nguyên nhân nghiệp vụ |
| Không chuẩn bị điều kiện để tới nhánh lồng nhau | Nhánh sâu không được thực thi | Đáp ứng các điều kiện dẫn đường trước |
| Cho rằng branch coverage 100% là condition coverage 100% | Điều kiện thành phần có thể chưa nhận cả true và false | Theo dõi condition coverage riêng |
| Bỏ qua default của switch | Giá trị không hỗ trợ chưa được kiểm tra | Thêm test default |
| Không mô phỏng exception | Nhánh catch và fallback chưa chạy | Fault injection ở đúng dependency |
| Loại nhánh khó kiểm thử không có lý do | Báo cáo coverage bị làm đẹp | Ghi exclusion và rủi ro được chấp nhận |
| Tính nhánh đã chạy là test pass | Có thể bỏ qua lỗi assertion | Theo dõi coverage và kết quả test riêng |
| Chỉ nhìn phần trăm tổng | Không biết nhánh nào còn thiếu | Review chi tiết theo Decision ID và Branch ID |
| Dùng branch coverage thay cho test nghiệp vụ | Có thể chạy đủ nhánh nhưng expected result sai | Liên kết nhánh với Rule ID và assertion |
| Không chạy lại sau thay đổi mã | Báo cáo không phản ánh build mới | Đo coverage trên đúng phiên bản cần phát hành |

## 17. Mẫu ghi nhận branch coverage và kết quả quyết định

Có thể dùng mẫu sau trong test design hoặc test report:

| Trường | Nội dung |
|---|---|
| Coverage Scope ID | Module, package hoặc chức năng |
| Build / Commit | Phiên bản mã được đo |
| Decision ID | Mã quyết định |
| Decision expression | Biểu thức điều kiện |
| Branch ID | Mã nhánh hoặc kết quả |
| Branch outcome | True, False, Case, Default, Catch hoặc Exit |
| Preconditions | Điều kiện để tới quyết định |
| Input data | Dữ liệu kích hoạt nhánh |
| Test Case ID | Test thực thi nhánh |
| Expected result | Hành vi cần xác minh |
| Execution result | Pass, Fail, Blocked, Skipped |
| Coverage evidence | Báo cáo công cụ hoặc trace |
| Exclusion rationale | Lý do loại trừ nếu có |
| Requirement / Rule ID | Liên kết yêu cầu và quy tắc |

Ví dụ ghi nhận rút gọn:

~~~text
Scope: SHIPPING-CALC
Build: release-candidate-12

D1 - customer.isActive
  B1 TRUE  -> TC-SHIP-03 -> Covered, Passed
  B2 FALSE -> TC-SHIP-01 -> Covered, Passed

D2 - order.isServiceable
  B3 TRUE  -> TC-SHIP-03 -> Covered, Passed
  B4 FALSE -> TC-SHIP-02 -> Covered, Passed

D3 - order.total >= 1000000
  B5 TRUE  -> TC-SHIP-03 -> Covered, Passed
  B6 FALSE -> TC-SHIP-04 -> Covered, Passed

D4 - order.region == INNER_CITY
  B7 TRUE  -> TC-SHIP-04 -> Covered, Passed
  B8 FALSE -> TC-SHIP-05 -> Covered, Passed
~~~

Đây là ví dụ định dạng. Báo cáo dự án cần lấy số liệu từ công cụ và test run thực tế, không dùng dữ liệu minh họa.

## 18. Checklist review trước khi chốt coverage

**Nhận diện quyết định**
- Đã xác định các điểm rẽ trong phạm vi chưa?
- Mỗi quyết định có danh sách kết quả và nhánh rõ chưa?
- Nhánh lồng nhau có tiền điều kiện để tiếp cận không?
- Switch có case và default cần kiểm tra không?
- Vòng lặp, catch, fallback và ternary đã được xem xét chưa?

**Thiết kế test**
- Mỗi nhánh có dữ liệu kích hoạt cụ thể chưa?
- Test có đi đến đúng điểm quyết định không?
- Có test cho cả true và false hoặc mọi case trong phạm vi không?
- Có phân biệt các nguyên nhân khác nhau cùng dẫn đến một nhánh không?
- Expected result có kiểm tra response, dữ liệu và tác dụng phụ không?

**Diễn giải coverage**
- Công cụ, phiên bản, phạm vi và mẫu số đã được ghi chưa?
- Branch coverage có được phân biệt với line, condition và MC/DC không?
- Nhánh chưa chạy đã được phân loại nguyên nhân chưa?
- Exclusion có lý do và phê duyệt phù hợp không?
- Test bị fail có được phân biệt với nhánh chưa thực thi không?

**Truy vết**
- Decision ID và Branch ID có ổn định không?
- Test Case ID có liên kết với Requirement ID hoặc Rule ID không?
- Có bằng chứng từ coverage report và kết quả thực thi không?
- Coverage được đo trên đúng build hoặc commit không?

## 19. Kết luận

Branch coverage đo mức độ các nhánh điều khiển đã được thực thi. Để thiết kế test, cần liệt kê từng quyết định, các kết quả true/false hoặc case/default, điều kiện dẫn đường và hành vi mong đợi. Test phải cung cấp dữ liệu để đi qua từng nhánh và xác minh cả kết quả lẫn tác dụng phụ.

Branch coverage bổ sung cho line coverage và kiểm thử dựa trên yêu cầu, nhưng không chứng minh từng điều kiện thành phần đã được kiểm tra độc lập, mọi tổ hợp đã được chạy hoặc logic nghiệp vụ hoàn toàn đúng. Khi cần, hãy kết hợp condition coverage, MC/DC, BVA, decision table và kiểm thử trạng thái. Báo cáo cần ghi rõ phạm vi, mẫu số, nhánh chưa chạy, exclusions và liên kết từ Decision ID đến Test Case ID để kết luận coverage có thể được kiểm chứng và truy vết.
