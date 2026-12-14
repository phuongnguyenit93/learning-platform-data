# Bao phủ câu lệnh và bao phủ nhánh

**Chương:** Độ bao phủ và số liệu  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích code coverage là gì và nó trả lời câu hỏi nào trong kiểm thử.
2. Phân biệt bao phủ câu lệnh (statement coverage) với bao phủ nhánh (branch coverage).
3. Tính tỷ lệ bao phủ từ số câu lệnh hoặc nhánh đã thực thi.
4. Đọc một đoạn mã có điều kiện và xác định các nhánh cần kiểm tra.
5. Thiết kế test case để tăng bao phủ mà vẫn xác minh expected có ý nghĩa.
6. Nhận diện giới hạn của số liệu bao phủ và tránh xem 100% coverage là bằng chứng phần mềm không có lỗi.
7. Hiểu sự khác nhau giữa branch coverage, condition coverage và path coverage ở mức cơ bản.
8. Diễn giải báo cáo coverage, xử lý code không thể thực thi và đặt ngưỡng theo rủi ro.
9. Kết hợp coverage với assertion, review, mutation testing và coverage theo yêu cầu.

## 1. Bao phủ mã nguồn trả lời câu hỏi gì?

Khi chạy test, ta muốn biết phần nào của chương trình đã thực sự được thực thi. Một bộ test có thể xác minh nhiều tình huống nghiệp vụ nhưng vẫn bỏ sót một câu lệnh hoặc nhánh điều kiện trong mã. Ngược lại, test có thể chạy qua mọi dòng code mà không kiểm tra kết quả có đúng hay không.

**Code coverage (độ bao phủ mã nguồn)** là nhóm số liệu cho biết test đã thực thi những phần nào của mã trong phạm vi đo. Hai thước đo cơ bản thường gặp là:

- **Statement coverage:** tỷ lệ câu lệnh có thể thực thi đã được chạy ít nhất một lần.
- **Branch coverage:** tỷ lệ kết quả của các quyết định điều khiển đã được thực thi.

Hai số liệu này bổ sung cho nhau. Bao phủ câu lệnh cho biết test có đi qua câu lệnh hay chưa. Bao phủ nhánh cho biết test đã kiểm tra các kết quả khác nhau của điều kiện hay chưa.

Coverage giúp tìm vùng mã chưa được chạy để nhóm cân nhắc bổ sung test. Nó không tự chứng minh logic đúng, yêu cầu đã đầy đủ hoặc người dùng đã được bảo vệ trước mọi lỗi.

## 2. Bao phủ câu lệnh (Statement Coverage)

### 2.1. Khái niệm

Bao phủ câu lệnh đo tỷ lệ các câu lệnh có thể thực thi đã được chạy trong ít nhất một lần thực thi test.

Công thức khái quát:

\[
\text{Statement Coverage} =
\frac{\text{Số câu lệnh đã thực thi}}
{\text{Tổng số câu lệnh có thể thực thi}}
\times 100\%
\]

Ví dụ, trong phạm vi được công cụ đo có 20 câu lệnh thực thi được. Test đã chạy qua 16 câu lệnh. Statement coverage là:

\[
\frac{16}{20}\times100\%=80\%
\]

Điều này cho biết 4 câu lệnh chưa được thực thi. Nhóm có thể xem chúng thuộc nhánh nào, có phải code chết, điều kiện hiếm hay một chức năng chưa có test.

### 2.2. Câu lệnh nào được tính?

Một câu lệnh thực thi có thể là:

- Gán giá trị cho biến.
- Gọi hàm.
- Trả về kết quả.
- Ném exception.
- Thực hiện thao tác trên đối tượng.
- Cập nhật trạng thái.

Comment, dòng trống và khai báo không tạo hành vi thực thi thường không được tính như statement. Tuy nhiên, cách công cụ phân chia statement có thể khác theo ngôn ngữ, compiler, bộ instrument và định dạng báo cáo.

Vì vậy, khi so sánh coverage giữa công cụ hoặc dự án, cần hiểu denominator mà công cụ đang dùng, phạm vi source được instrument và các quy tắc loại trừ.

### 2.3. Ví dụ đơn giản

~~~typescript
function shippingLabel(isExpress: boolean): string {
  const standard = "STANDARD";
  if (isExpress) {
    return "EXPRESS";
  }
  return standard;
}
~~~

Các câu lệnh có thể thực thi trong ví dụ:

1. Khởi tạo standard.
2. Trả về EXPRESS.
3. Trả về standard.

Nếu chỉ có test gọi hàm với isExpress = true, câu lệnh 1 và 2 được thực thi; câu lệnh 3 chưa được chạy. Theo cách đếm minh họa, statement coverage là 2/3, xấp xỉ 66,7%.

Thêm test với isExpress = false sẽ thực thi câu lệnh 3. Khi đó cả ba câu lệnh đã được chạy và statement coverage đạt 100%.

### 2.4. Điều statement coverage không cho biết

Nếu test chỉ gọi hàm với isExpress = true, nó chưa chứng minh nhánh false hoạt động đúng. Nó chỉ chứng minh các câu lệnh trên đường đi true đã được thực thi.

Một câu lệnh có thể được chạy nhưng kết quả của nó không được assertion. Ví dụ, hàm trả về giá trị sai nhưng test chỉ gọi hàm mà không kiểm tra kết quả; coverage vẫn tăng dù test không phát hiện defect.

## 3. Bao phủ nhánh (Branch Coverage)

### 3.1. Khái niệm

Bao phủ nhánh đo tỷ lệ các kết quả của quyết định điều khiển đã được thực thi. Với một điều kiện Boolean thông thường, thường có hai kết quả:

- True: điều kiện đúng.
- False: điều kiện sai.

Với switch, vòng lặp, toán tử điều kiện hoặc xử lý exception, công cụ có thể xác định các nhánh theo cách riêng. Cần đọc định nghĩa của công cụ đang sử dụng.

Công thức khái quát:

\[
\text{Branch Coverage} =
\frac{\text{Số nhánh đã thực thi}}
{\text{Tổng số nhánh được đo}}
\times 100\%
\]

Nếu chương trình có 12 nhánh và test đã đi qua 9 nhánh, branch coverage là 75%.

### 3.2. Một quyết định có nhiều kết quả

Ví dụ:

~~~typescript
function canAccess(isAuthenticated: boolean): boolean {
  if (isAuthenticated) {
    return true;
  }
  return false;
}
~~~

Quyết định isAuthenticated có hai nhánh:

- True: thực hiện return true.
- False: thực hiện return false.

Nếu test chỉ truyền true, branch coverage của quyết định này là 1/2 = 50%. Thêm test false sẽ kiểm tra nhánh còn lại và đạt 100% branch coverage cho quyết định đó.

### 3.3. Bao phủ nhánh không đồng nghĩa bao phủ mọi đường đi

Branch coverage xác minh từng kết quả nhánh đã được thực thi ít nhất một lần. Nó không bảo đảm mọi tổ hợp đường đi qua nhiều quyết định đều đã được kiểm tra.

Nếu có nhiều điều kiện nối tiếp hoặc lồng nhau, số đường đi có thể tăng nhanh. Một bộ test có 100% branch coverage vẫn có thể chưa thực hiện một tổ hợp điều kiện quan trọng.

## 4. Ví dụ so sánh statement coverage và branch coverage

Xét hàm tính phí giao hàng:

~~~typescript
function calculateShippingFee(
  orderTotal: number,
  isMember: boolean
): number {
  let fee = 30000;

  if (orderTotal >= 500000) {
    fee = 0;
  } else if (isMember) {
    fee = 10000;
  }

  return fee;
}
~~~

Quy tắc:

- Đơn từ 500.000 trở lên được miễn phí giao hàng.
- Nếu đơn thấp hơn 500.000 và khách là thành viên, phí là 10.000.
- Trường hợp còn lại phí là 30.000.

### 4.1. Xác định câu lệnh

Để minh họa, xem các câu lệnh có thể thực thi:

1. Khởi tạo fee = 30000.
2. Gán fee = 0.
3. Gán fee = 10000.
4. Trả về fee.

Đây là cách đếm khái niệm cho ví dụ. Công cụ thực tế có thể báo cáo chi tiết statement/line theo quy tắc instrument của ngôn ngữ.

### 4.2. Xác định nhánh

Có hai quyết định:

**Quyết định A:** orderTotal >= 500000

- A-True: miễn phí giao hàng.
- A-False: tiếp tục xét điều kiện thành viên.

**Quyết định B:** isMember, chỉ được đánh giá khi A-False

- B-True: phí 10.000.
- B-False: giữ phí mặc định 30.000.

Tổng cộng có bốn kết quả nhánh cần được thực thi theo mô hình này.

### 4.3. Bộ test chỉ có hai trường hợp

| Test | orderTotal | isMember | Kết quả mong đợi | Nhánh được đi qua |
|---|---:|---|---:|---|
| T1 | 600000 | false | 0 | A-True |
| T2 | 200000 | true | 10000 | A-False, B-True |

Hai test này thực thi cả bốn câu lệnh đã liệt kê:

- T1 chạy khởi tạo, gán 0 và return.
- T2 chạy khởi tạo, gán 10000 và return.

Statement coverage đạt 4/4 = 100%.

Nhưng nhánh B-False chưa được thực thi. Các nhánh đã chạy là A-True, A-False và B-True, tức 3/4 = 75% branch coverage.

### 4.4. Bổ sung trường hợp thứ ba

| Test | orderTotal | isMember | Kết quả mong đợi | Nhánh được đi qua |
|---|---:|---|---:|---|
| T3 | 200000 | false | 30000 | A-False, B-False |

Sau khi thêm T3:

- Tất cả câu lệnh vẫn đã được thực thi: statement coverage 100%.
- Cả bốn nhánh đều đã được thực thi: branch coverage 100%.

Ví dụ này cho thấy 100% statement coverage không tự động dẫn tới 100% branch coverage.

## 5. Quy trình tính coverage cho một đoạn mã

Có thể thực hiện theo các bước:

1. Xác định phạm vi mã được đo.
2. Liệt kê câu lệnh có thể thực thi.
3. Xác định các quyết định điều khiển và kết quả nhánh.
4. Ghi test case và đường đi mà mỗi test thực hiện.
5. Đánh dấu câu lệnh và nhánh đã được chạy.
6. Tính tỷ lệ theo denominator của công cụ.
7. Xem xét phần chưa bao phủ và quyết định có cần bổ sung test hay không.

### 5.1. Bảng theo dõi thủ công

| Thành phần | Tổng | Đã chạy | Chưa chạy |
|---|---:|---:|---:|
| Statement | 10 | 8 | 2 |
| Branch outcome | 8 | 6 | 2 |

Kết quả:

- Statement coverage = 8/10 = 80%.
- Branch coverage = 6/8 = 75%.

Không cộng hai tỷ lệ thành một số duy nhất. Mỗi số đo trả lời một câu hỏi khác nhau.

### 5.2. Đọc báo cáo coverage

Báo cáo thường có:

- Tổng statement/line được đo.
- Tổng branch được đo.
- Phần trăm đã bao phủ.
- File, class hoặc function chưa đạt.
- Dòng hoặc nhánh chưa được thực thi.
- Danh sách file được loại trừ.

Hãy mở phần mã chưa bao phủ để hiểu lý do. Không nên chỉ nhìn con số tổng của cả repository vì một module quan trọng có thể có coverage thấp nhưng bị che bởi nhiều file tiện ích có coverage cao.

## 6. Cách thiết kế test để tăng bao phủ câu lệnh

Để tăng statement coverage:

- Tìm câu lệnh chưa được thực thi.
- Xác định điều kiện hoặc trạng thái dẫn tới câu lệnh đó.
- Tạo test với precondition phù hợp.
- Kiểm tra kết quả hoặc side effect có ý nghĩa.
- Xác minh test thực sự đi qua câu lệnh cần kiểm tra.

Ví dụ, một câu lệnh xử lý mã giảm giá hết hạn chưa được chạy. Có thể tạo dữ liệu mã đã hết hạn, gửi request áp dụng mã và xác minh hệ thống từ chối với error code phù hợp.

Không nên tạo một test chỉ để chạy qua dòng code mà không assertion. Mục tiêu là kiểm tra hành vi của câu lệnh trong một tình huống có ý nghĩa.

## 7. Cách thiết kế test để tăng bao phủ nhánh

### 7.1. Liệt kê hai phía của quyết định

Với mỗi điều kiện, hỏi:

- Điều kiện đúng sẽ xảy ra khi nào?
- Điều kiện sai sẽ xảy ra khi nào?
- Hai kết quả có expected khác nhau không?
- Có trạng thái hoặc side effect cần xác minh riêng không?

Ví dụ:

~~~typescript
if (account.isActive && account.hasPermission) {
  grantAccess();
} else {
  denyAccess();
}
~~~

Ít nhất cần kiểm tra:

- Cả hai điều kiện đúng để vào nhánh grant.
- Có điều kiện sai để vào nhánh deny.

Tuy nhiên, nếu muốn kiểm tra riêng từng điều kiện, cần thêm các trường hợp mà một điều kiện đúng và điều kiện còn lại sai. Đây là chủ đề condition coverage và sẽ được phân biệt ở phần sau.

### 7.2. Với else-if

Mỗi điều kiện phía sau có thể chỉ được đánh giá khi các điều kiện trước đó sai. Cần thiết kế dữ liệu để đi tới được từng nhánh.

Ví dụ:

~~~typescript
if (status === "CANCELLED") {
  return "CLOSED";
} else if (status === "PENDING") {
  return "WAITING";
} else {
  return "ACTIVE";
}
~~~

Test nên bao gồm CANCELLED, PENDING và một trạng thái khác hợp lệ để đi qua ba kết quả.

### 7.3. Với switch

Xem từng case và default:

~~~typescript
function feeCategory(type: string): number {
  switch (type) {
    case "STANDARD":
      return 10000;
    case "EXPRESS":
      return 30000;
    default:
      return 0;
  }
}
~~~

Nếu default là hành vi dự kiến cho loại không được hỗ trợ, hãy có test cho default. Nếu input không hợp lệ phải bị từ chối thay vì trả 0, test cần phản ánh đúng contract.

### 7.4. Với vòng lặp

Vòng lặp có thể có nhánh điều kiện tiếp tục và dừng. Các tình huống hữu ích:

- Không có phần tử.
- Có đúng một phần tử.
- Có nhiều phần tử.
- Điều kiện dừng xảy ra sau một số vòng.

Đừng mặc định chạy vòng lặp một lần là đã kiểm tra đầy đủ mọi tình huống.

## 8. Branch coverage, condition coverage và path coverage

Các số liệu này liên quan nhưng không giống nhau.

| Thước đo | Điều đo | Câu hỏi chính |
|---|---|---|
| Statement coverage | Câu lệnh đã thực thi | Dòng/câu lệnh nào đã chạy? |
| Branch coverage | Kết quả nhánh của quyết định | Mỗi quyết định đã đi qua các kết quả nào? |
| Condition coverage | Mỗi điều kiện Boolean thành phần nhận true và false | Từng điều kiện con đã có cả hai giá trị chưa? |
| Path coverage | Các đường đi kết hợp qua chương trình | Những tổ hợp đường đi nào đã được chạy? |

### 8.1. Ví dụ condition coverage

~~~typescript
if (isAuthenticated && hasPermission) {
  showDashboard();
} else {
  showDenied();
}
~~~

Có hai điều kiện:

- C1: isAuthenticated.
- C2: hasPermission.

Một bộ test:

| Test | isAuthenticated | hasPermission | Kết quả |
|---|---|---|---|
| T1 | true | true | showDashboard |
| T2 | false | true | showDenied |
| T3 | true | false | showDenied |

Bộ test này làm mỗi điều kiện nhận cả true và false. Nó cũng đi qua hai nhánh của quyết định tổng thể.

Nếu chỉ dùng T1 và T2, branch coverage có thể đạt cả nhánh true và false, nhưng C2 chỉ nhận true. Vì vậy condition coverage chưa đạt đầy đủ.

### 8.2. Path coverage

Khi chương trình có nhiều quyết định nối tiếp, số đường đi có thể tăng theo cấp số nhân. Vòng lặp có thể tạo số đường đi không giới hạn nếu không giới hạn số lần lặp.

Vì vậy, path coverage toàn phần thường không thực tế cho chương trình lớn. Nhóm có thể chọn các đường đi quan trọng dựa trên rủi ro, trạng thái và requirement.

### 8.3. MC/DC là gì?

Modified Condition/Decision Coverage (MC/DC) là một tiêu chí nghiêm ngặt hơn được dùng trong một số lĩnh vực có yêu cầu bảo đảm cao. Nó yêu cầu chứng minh mỗi điều kiện thành phần có thể độc lập làm thay đổi kết quả của quyết định trong các điều kiện thích hợp.

MC/DC không đồng nghĩa với branch coverage hoặc condition coverage. Việc áp dụng cần hiểu chính xác tiêu chuẩn, cách phân tích biểu thức Boolean và quy định của lĩnh vực.

## 9. Các trường hợp đặc biệt khi đo nhánh

### 9.1. Toán tử AND và OR có short-circuit

Với biểu thức:

~~~typescript
if (user.isActive && user.hasPermission) {
  allow();
}
~~~

Nếu isActive là false, runtime có thể không đánh giá hasPermission. Một test đi vào nhánh false chưa chắc đã làm từng điều kiện con nhận đủ cả true và false.

Branch coverage và condition coverage vì thế có thể cho kết quả khác nhau.

### 9.2. Toán tử điều kiện

~~~typescript
const label = isPremium ? "PREMIUM" : "BASIC";
~~~

Toán tử điều kiện có hai kết quả. Một test chỉ với isPremium = true chưa thực thi nhánh BASIC.

### 9.3. Exception handling

~~~typescript
try {
  await repository.save(order);
  return "SAVED";
} catch (error) {
  return "FAILED";
}
~~~

Nếu chỉ test repository thành công, nhánh catch chưa được chạy. Có thể dùng fake repository ném lỗi để xác minh xử lý failure. Cần phân biệt exception được dự kiến với lỗi bất ngờ.

### 9.4. Optional chaining và nullish coalescing

Các toán tử như optional chaining hoặc nullish coalescing có thể tạo nhiều kết quả điều khiển. Công cụ có thể báo cáo theo cách khác nhau tùy ngôn ngữ và instrumentation. Đọc báo cáo ở mức mã nguồn và hiểu semantics của runtime.

### 9.5. Generated code và code không thể thực thi

Một số file sinh tự động, adapter, migration hoặc mã nền tảng có thể không thuộc phạm vi coverage cần đánh giá. Nếu loại trừ, phải có lý do, phạm vi và quy tắc nhất quán. Không loại file chỉ để tăng phần trăm.

## 10. 100% coverage có chứng minh không có defect?

Không. 100% statement coverage chỉ cho biết tất cả câu lệnh được công cụ tính trong phạm vi đã được chạy ít nhất một lần. 100% branch coverage cho biết các kết quả nhánh được đo đã được thực thi.

Chúng không chứng minh:

- Expected trong test là đúng.
- Assertion đủ mạnh.
- Mọi tổ hợp dữ liệu đã được kiểm tra.
- Mọi trạng thái nghiệp vụ đều được bao phủ.
- Hệ thống đáp ứng hiệu năng hoặc bảo mật.
- Người dùng có trải nghiệm tốt.
- Không có race condition hoặc lỗi phụ thuộc môi trường.

Ví dụ:

~~~typescript
function isEligible(age: number): boolean {
  if (age >= 18) {
    return true;
  }
  return false;
}
~~~

Test có thể chạy cả hai nhánh nhưng chỉ kiểm tra hàm trả về kiểu Boolean, không kiểm tra giá trị mong đợi cho từng độ tuổi. Coverage có thể đạt 100% trong khi assertion không phát hiện logic bị đảo.

Một ví dụ khác là test gọi hàm, nhưng không assertion kết quả. Câu lệnh và nhánh vẫn được thực thi; coverage tăng nhưng chất lượng kiểm tra thấp.

## 11. Kết hợp coverage với assertion có ý nghĩa

Để coverage có giá trị:

1. Test phải có mục tiêu rõ.
2. Expected phải dựa trên requirement hoặc contract.
3. Assertion phải kiểm tra kết quả quan trọng.
4. Các nhánh lỗi cần kiểm tra cả trạng thái và side effect.
5. Test cần dữ liệu đại diện và giá trị biên.
6. Failure phải tạo bằng chứng có thể chẩn đoán.

Ví dụ, khi kiểm tra nhánh không đủ tồn kho:

- API trả error code phù hợp.
- Không tạo đơn thành công.
- Không giữ tồn kho trái quy tắc.
- Không gọi payment gateway.
- Trạng thái giỏ hàng được giữ theo contract.

Chỉ kiểm tra response 409 có thể chưa đủ nếu side effect đã xảy ra trước khi response được trả về.

## 12. Coverage theo rủi ro và phạm vi

Không phải mọi dòng code đều có mức rủi ro giống nhau. Một đoạn xử lý thanh toán, phân quyền hoặc chuyển trạng thái có thể quan trọng hơn một hàm format nội dung.

Khi xem xét coverage:

- Ưu tiên logic có tác động lớn tới tiền, dữ liệu, quyền truy cập và trạng thái.
- Kiểm tra các nhánh từ chối và lỗi dependency.
- Xem xét code mới thay đổi, không chỉ tổng thể repository.
- Tìm nhánh hiếm nhưng có hậu quả lớn.
- Ghi rõ vùng chưa bao phủ và lý do chấp nhận rủi ro.

### 12.1. Coverage toàn dự án và coverage theo file

Một báo cáo tổng thể có thể che giấu file quan trọng chưa được kiểm tra. Nên xem thêm:

- Coverage theo package/module.
- Coverage theo file và function.
- Coverage của code mới hoặc code thay đổi.
- Branch chưa chạy ở các đoạn có rủi ro cao.

### 12.2. Không đặt ngưỡng phần trăm tùy tiện

Ngưỡng coverage có thể giúp ngăn chất lượng suy giảm, nhưng một con số chung không phù hợp cho mọi dự án. Hãy đặt ngưỡng theo baseline, loại mã, rủi ro và khả năng duy trì. Có thể đặt ngưỡng riêng cho code mới hoặc vùng nhạy cảm.

### 12.3. Coverage tăng nhưng chất lượng không tăng

Một test có thể chạy qua nhiều dòng nhưng không có assertion. Một test khác có thể kiểm tra sâu một quy tắc nhưng chỉ chạy ít dòng. Vì vậy, không đánh giá đóng góp của test chỉ bằng số dòng coverage tăng.

## 13. Dùng công cụ đo coverage

Hầu hết ngôn ngữ và framework hiện đại có công cụ đo coverage hoặc tích hợp với công cụ chuyên dụng.

Một quy trình phổ biến:

1. Chạy test với coverage instrumentation.
2. Thu dữ liệu các statement/branch đã thực thi.
3. Tạo báo cáo HTML, XML hoặc định dạng máy đọc.
4. Xem phần chưa bao phủ.
5. Đối chiếu với test và rủi ro.
6. Lưu báo cáo trong CI để so sánh giữa các build.

### 13.1. Ví dụ lệnh minh họa

~~~bash
# Ví dụ với Jest
npx jest --coverage

# Ví dụ với pytest và pytest-cov
pytest --cov=src --cov-report=term-missing --cov-report=html
~~~

Lệnh thực tế tùy cấu hình dự án. Cần xác minh công cụ đang đo statement, branch, function hay line và cách xử lý source map/generated code.

### 13.2. Đọc vùng chưa bao phủ

Khi mở báo cáo:

- Xác định câu lệnh chưa chạy.
- Xác định điều kiện khiến nhánh chưa chạy.
- Kiểm tra nhánh có thể xảy ra trong production không.
- Kiểm tra test setup có thể tạo điều kiện đó không.
- Xác định expected và assertion phù hợp.
- Nếu không thể xảy ra, chứng minh và ghi lý do loại trừ hoặc xem xét loại bỏ code chết.

### 13.3. Lưu báo cáo theo build

Lưu:

- Commit/build ID.
- Phiên bản công cụ.
- Phạm vi source.
- Cấu hình exclude.
- Statement và branch coverage.
- Danh sách file chưa đạt.

Điều này giúp so sánh kết quả giữa các lần chạy mà không nhầm lẫn do đổi công cụ hoặc phạm vi đo.

## 14. Những sai lầm thường gặp khi dùng coverage

| Sai lầm | Vì sao không tốt | Cách cải thiện |
|---|---|---|
| Đồng nhất statement và branch coverage | Bỏ sót nhánh chưa chạy | Theo dõi hai số riêng |
| Cho rằng 100% coverage nghĩa là không có lỗi | Coverage không đánh giá tính đúng của expected | Review assertion và requirement |
| Chỉ nhìn phần trăm tổng | Che giấu vùng rủi ro cao | Xem theo file, module và code mới |
| Viết test chỉ để chạy qua dòng | Tạo coverage giả về mặt chất lượng | Assertion kết quả và side effect |
| Không test nhánh false | Bỏ sót xử lý từ chối | Liệt kê kết quả của từng quyết định |
| Bỏ qua nhánh exception | Lỗi phục hồi chưa được kiểm tra | Dùng fake/stub tạo lỗi có chủ đích |
| Loại file tùy tiện | Làm số liệu đẹp nhưng mất ý nghĩa | Ghi lý do và review exclusions |
| Chạy coverage khác cấu hình giữa các build | So sánh sai | Chuẩn hóa công cụ và phạm vi |
| Ép mọi module cùng một ngưỡng | Không phản ánh rủi ro | Đặt mục tiêu theo loại code và rủi ro |
| Chạy thêm test nhưng không assertion | Tăng số liệu mà không tăng khả năng phát hiện lỗi | Kiểm tra expected cụ thể |

## 15. Quy trình cải thiện coverage một cách có mục tiêu

Khi coverage thấp, không nên thêm test ngẫu nhiên. Có thể làm theo quy trình:

1. Đọc báo cáo để tìm vùng chưa bao phủ.
2. Mở mã nguồn và xác định statement/branch cụ thể.
3. Tìm requirement hoặc quy tắc tương ứng.
4. Xác định điều kiện để đi vào phần chưa chạy.
5. Thiết kế test case với dữ liệu phù hợp.
6. Viết assertion cho kết quả và side effect.
7. Chạy test và xác minh phần coverage thay đổi đúng dự kiến.
8. Review test để bảo đảm không phụ thuộc implementation quá mức.
9. Cập nhật báo cáo và ghi rủi ro còn lại.

Nếu nhánh không thể thực thi vì code chết hoặc điều kiện mâu thuẫn, hãy điều tra thiết kế thay vì tạo test giả tạo để chạy qua nó.

## 16. Bài tập vận dụng

### Bài tập 1 — Tính statement coverage

**Tình huống:** Một hàm có 10 câu lệnh có thể thực thi. Bộ test hiện tại đã chạy qua 7 câu lệnh.

Hãy tính statement coverage và nêu ý nghĩa.

**Gợi ý đáp án:**

\[
\frac{7}{10}\times100\%=70\%
\]

Ba câu lệnh chưa được thực thi. Cần xem chúng thuộc chức năng, điều kiện hoặc nhánh nào; không thể kết luận chất lượng test chỉ từ 70%.

### Bài tập 2 — Tính branch coverage

**Tình huống:** Một đoạn code có 6 kết quả nhánh được công cụ đo. Test đã thực thi 5 kết quả.

Hãy tính branch coverage.

**Gợi ý đáp án:**

\[
\frac{5}{6}\times100\%\approx83.33\%
\]

Một nhánh chưa chạy. Cần tìm điều kiện dẫn tới nhánh đó và xác định expected cần kiểm tra.

### Bài tập 3 — Phân tích hai quyết định

~~~typescript
function accessLevel(isActive: boolean, isAdmin: boolean): string {
  if (isActive && isAdmin) {
    return "ADMIN";
  }
  return "USER";
}
~~~

Với hai test sau:

- T1: isActive = true, isAdmin = true.
- T2: isActive = false, isAdmin = true.

Hãy cho biết branch coverage và condition coverage có thể khác nhau thế nào.

**Gợi ý đáp án:**

Hai test đi qua nhánh true và false của quyết định tổng thể, nên branch coverage của quyết định có thể đạt 100%. Tuy nhiên, isAdmin chỉ nhận true, chưa có trường hợp false; condition coverage chưa đạt đầy đủ. Có thể thêm T3 với isActive = true, isAdmin = false để kiểm tra điều kiện thứ hai ở giá trị false.

### Bài tập 4 — Đề xuất test cho nhánh chưa chạy

**Tình huống:** Trong hàm tính phí giao hàng ở phần 4, branch B-False chưa được thực thi.

Hãy tạo test và expected.

**Gợi ý đáp án:**

- Input: orderTotal = 200000, isMember = false.
- Expected: fee = 30000.
- Nhánh được đi qua: A-False và B-False.
- Assertion: kết quả phí đúng 30.000.

### Bài tập 5 — Đánh giá tuyên bố coverage

**Tình huống:** Nhóm báo cáo 100% statement coverage và tuyên bố chức năng thanh toán đã được kiểm thử đầy đủ.

Hãy nêu ít nhất bốn câu hỏi cần hỏi trước khi chấp nhận kết luận.

**Gợi ý đáp án:**

- Branch coverage có đạt không?
- Các nhánh declined, timeout, pending và retry đã được kiểm tra chưa?
- Assertion có kiểm tra trạng thái đơn và giao dịch không?
- Có kiểm tra idempotency và side effect không?
- Expected có căn cứ từ contract không?
- Có test tích hợp với adapter/provider sandbox không?

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Statement coverage đo điều gì?  
**Đáp án:** Tỷ lệ câu lệnh có thể thực thi đã được chạy ít nhất một lần.

**Câu 2.** Branch coverage đo điều gì?  
**Đáp án:** Tỷ lệ kết quả nhánh của các quyết định được thực thi.

**Câu 3.** Vì sao 100% statement coverage chưa chắc đạt 100% branch coverage?  
**Đáp án:** Một bộ test có thể thực thi mọi câu lệnh ở ít nhất một đường đi nhưng chưa đi qua tất cả kết quả true/false của từng quyết định.

**Câu 4.** Branch coverage có bảo đảm mọi đường đi được kiểm tra không?  
**Đáp án:** Không. Nó chỉ yêu cầu các kết quả nhánh được thực thi, không bao phủ mọi tổ hợp đường đi.

**Câu 5.** Condition coverage khác branch coverage thế nào?  
**Đáp án:** Condition coverage xem từng điều kiện Boolean thành phần có nhận cả true và false hay chưa; branch coverage xem kết quả của quyết định tổng thể.

**Câu 6.** Vì sao không nên đặt mục tiêu coverage chỉ để đạt một phần trăm?  
**Đáp án:** Test có thể chạy code mà không kiểm tra kết quả đúng; coverage phải được diễn giải cùng requirement, assertion và rủi ro.

**Câu 7.** Khi nào cần loại trừ một file khỏi coverage?  
**Đáp án:** Khi có lý do kỹ thuật hoặc phạm vi rõ ràng, được ghi nhận và review; không loại trừ chỉ để tăng tỷ lệ.

## Ghi nhớ

Bao phủ câu lệnh cho biết các câu lệnh có thể thực thi đã được chạy hay chưa. Bao phủ nhánh cho biết các kết quả của quyết định điều khiển đã được thực thi hay chưa. Một bộ test có thể đạt 100% statement coverage nhưng vẫn bỏ sót nhánh false hoặc nhánh exception; ví dụ phí giao hàng cho thấy hai test có thể chạy qua mọi câu lệnh nhưng chỉ đạt 75% branch coverage.

Hãy đọc báo cáo theo file và vùng rủi ro, xác định điều kiện của nhánh chưa chạy, rồi thiết kế test có expected và assertion rõ ràng. Phân biệt branch coverage với condition coverage và path coverage; hiểu cách công cụ tính denominator và loại trừ. Coverage là tín hiệu giúp tìm khoảng trống thực thi, không phải thước đo trực tiếp chứng minh chất lượng hay không có defect. Giá trị của nó đến từ việc kết hợp với requirement, dữ liệu phù hợp, assertion có ý nghĩa, review và ưu tiên theo rủi ro.
