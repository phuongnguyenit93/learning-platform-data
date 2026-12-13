# Độ bao phủ kiểm thử đo điều gì và không chứng minh điều gì

Độ bao phủ kiểm thử (test coverage) cho biết trong một lần chạy test, những phần nào của mã nguồn đã được thực thi. Chỉ số này giúp nhóm tìm các dòng, hàm hoặc nhánh chưa được test đi qua, từ đó xác định nơi cần bổ sung bằng chứng kiểm thử.

Coverage không đo trực tiếp test có kiểm tra đúng hành vi hay không. Một test có thể chạy qua mọi dòng mà không xác minh kết quả; khi đó báo cáo vẫn có thể hiển thị tỷ lệ cao nhưng lỗi nghiệp vụ vẫn lọt qua. Vì vậy, coverage là tín hiệu về phạm vi thực thi của test, cần được đọc cùng assertion, dữ liệu kiểm thử, yêu cầu nghiệp vụ và các loại kiểm tra khác.

Trong quy trình continuous inspection, coverage thường được thu thập khi chạy test ở máy lập trình viên hoặc CI, gắn với commit và pull request (PR), rồi dùng để theo dõi mã mới và hỗ trợ quality gate. Bài học này giải thích các loại coverage, cách tính và đọc báo cáo, giới hạn của phép đo và cách dùng nó để cải thiện chất lượng kiểm thử.

## 1. Coverage là gì?

Coverage là phép đo tỷ lệ các phần tử mã có thể thực thi đã được chạy trong một tập test. Phần tử được đo phụ thuộc vào loại coverage mà công cụ hỗ trợ, chẳng hạn dòng lệnh, câu lệnh, hàm, nhánh hoặc điều kiện con.

Công cụ thường thu thập dữ liệu bằng cách chèn instrumentation vào mã, dùng bộ runtime hỗ trợ coverage hoặc phân tích dữ liệu thực thi được tạo ra khi test chạy. Sau đó, công cụ đối chiếu dữ liệu này với mã nguồn để xác định phần nào đã được thực thi.

Một báo cáo coverage thường có thể cho biết:

- Tổng số phần tử có thể thực thi trong phạm vi đo.
- Số phần tử đã được test thực thi.
- Số phần tử chưa được thực thi.
- Tỷ lệ coverage theo từng loại.
- Tệp, hàm, dòng hoặc nhánh chưa được bao phủ.
- Coverage tổng thể, theo module hoặc chỉ trên mã mới.

Coverage phản ánh những gì đã xảy ra trong lần chạy test được ghi nhận. Nó không tự chứng minh rằng mọi đầu vào quan trọng đã được thử, mọi kết quả đã được xác minh hoặc hệ thống không còn lỗi.

## 2. Các loại coverage phổ biến

Các loại coverage khác nhau trả lời những câu hỏi khác nhau. Khi xem báo cáo, cần biết công cụ đang đo loại nào và mẫu số được xác định ra sao.

### 2.1. Line coverage

Line coverage đo tỷ lệ dòng mã có thể thực thi đã được chạy ít nhất một lần.

\[
\text{Line coverage} =
\frac{\text{Số dòng đã thực thi}}
{\text{Tổng số dòng có thể thực thi}}
\times 100\%
\]

Ví dụ, một module có 100 dòng có thể thực thi; trong lần chạy test, 85 dòng được thực thi:

\[
\frac{85}{100}\times100\%=85\%
\]

Line coverage dễ hiểu và hữu ích để tìm vùng mã chưa được test đi qua. Tuy nhiên, một dòng có thể chứa nhiều biểu thức hoặc điều kiện. Chạy qua dòng đó không đồng nghĩa mọi kết quả bên trong đã được kiểm tra.

### 2.2. Statement coverage

Statement coverage đo tỷ lệ câu lệnh được thực thi. Một dòng có thể chứa nhiều câu lệnh; ngược lại, một câu lệnh có thể trải trên nhiều dòng.

Ví dụ:

~~~javascript
const total = price + tax; log(total);
~~~

Dòng trên có thể chứa hai câu lệnh. Nếu chỉ gọi phần tính tổng mà không chạy lời gọi log, line coverage và statement coverage có thể cho kết quả khác nhau tùy công cụ.

Statement coverage giúp nhìn chính xác hơn ở cấp câu lệnh trong một số ngôn ngữ, nhưng vẫn không cho biết các nhánh quyết định đã được đi qua đầy đủ hay chưa.

### 2.3. Function coverage

Function coverage đo tỷ lệ hàm có thể thực thi đã được gọi trong test.

\[
\text{Function coverage} =
\frac{\text{Số hàm đã được gọi}}
{\text{Tổng số hàm thuộc phạm vi đo}}
\times 100\%
\]

Ví dụ, module có 20 hàm và test gọi 15 hàm, function coverage là 75%.

Chỉ số này giúp phát hiện hàm hoàn toàn chưa được kiểm thử. Tuy nhiên, một hàm có thể được gọi nhưng chỉ chạy một nhánh rất nhỏ. Vì vậy, function coverage không thay thế line hoặc branch coverage.

### 2.4. Branch coverage

Branch coverage đo tỷ lệ kết quả của các điểm quyết định đã được thực thi. Với một câu lệnh if, thường có ít nhất hai kết quả: điều kiện đúng và điều kiện sai.

~~~javascript
function shippingFee(weight) {
  if (weight > 20) {
    return 100;
  }

  return 30;
}
~~~

Nếu test chỉ gọi hàm với weight bằng 25, nhánh điều kiện đúng đã chạy nhưng nhánh sai chưa chạy. Branch coverage cho thấy thiếu một kết quả quyết định, dù hàm đã được gọi và một số dòng đã thực thi.

\[
\text{Branch coverage} =
\frac{\text{Số nhánh đã thực thi}}
{\text{Tổng số nhánh có thể thực thi}}
\times 100\%
\]

Branch coverage thường hữu ích hơn line coverage khi cần tìm những quyết định chưa được kiểm tra. Tuy nhiên, định nghĩa nhánh có thể khác giữa công cụ và ngôn ngữ, đặc biệt với switch, exception, toán tử logic và biểu thức điều kiện rút gọn.

### 2.5. Condition coverage

Condition coverage đo xem từng điều kiện con trong một biểu thức logic đã nhận đủ giá trị true và false hay chưa.

Ví dụ:

~~~javascript
function canAccess(user, resource) {
  return user.isActive && user.hasPermission && resource.isAvailable;
}
~~~

Biểu thức có ba điều kiện con. Test cần tạo tình huống để từng điều kiện con được đánh giá với cả true và false, trong khi các điều kiện khác được sắp xếp phù hợp để điều kiện cần kiểm tra thực sự được đánh giá.

Điều này quan trọng vì ngôn ngữ có thể dùng short-circuit evaluation. Trong biểu thức A && B, nếu A là false thì B không được đánh giá. Một test với A=false không chứng minh B đã nhận giá trị false.

Condition coverage không nhất thiết kiểm tra mọi tổ hợp có thể có của các điều kiện. Nếu có ba điều kiện boolean độc lập, số tổ hợp lý thuyết là tám; việc mỗi điều kiện từng nhận true và false không đồng nghĩa cả tám tổ hợp đã được chạy.

### 2.6. Modified Condition/Decision Coverage (MC/DC)

MC/DC là tiêu chí kiểm thử mạnh hơn, thường được dùng trong các hệ thống có yêu cầu an toàn nghiêm ngặt. Mục tiêu là chứng minh mỗi điều kiện con có thể làm thay đổi kết quả quyết định một cách độc lập, trong khi các điều kiện khác được giữ phù hợp.

Với quyết định A && B, một tập test minh họa có thể là:

| Test | A | B | Kết quả |
|---|---|---|---|
| 1 | true | true | true |
| 2 | false | true | false |
| 3 | true | false | false |

Test 1 và 2 cho thấy thay đổi A làm thay đổi kết quả khi B giữ true. Test 1 và 3 cho thấy thay đổi B làm thay đổi kết quả khi A giữ true.

MC/DC không phải tiêu chí mặc định cho mọi ứng dụng. Nó thường được chọn khi tiêu chuẩn ngành hoặc đánh giá an toàn yêu cầu. Công cụ cần hỗ trợ cách đo tương ứng và nhóm phải hiểu chính xác tiêu chí đang áp dụng.

### 2.7. So sánh các loại coverage

| Loại | Đơn vị đo | Phát hiện tốt | Không chứng minh được |
|---|---|---|---|
| Line | Dòng mã thực thi | Dòng chưa từng chạy | Mọi câu lệnh hoặc nhánh trên dòng đều được kiểm tra |
| Statement | Câu lệnh | Câu lệnh chưa thực thi | Kết quả của mọi điều kiện |
| Function | Hàm | Hàm chưa được gọi | Các nhánh trong hàm đã được chạy |
| Branch | Kết quả nhánh | Nhánh quyết định chưa được đi qua | Mọi tổ hợp điều kiện đều được kiểm tra |
| Condition | Điều kiện con | Điều kiện chưa nhận đủ true/false | Mỗi điều kiện độc lập làm thay đổi quyết định |
| MC/DC | Tác động độc lập của điều kiện | Điều kiện con ảnh hưởng quyết định | Mọi trạng thái, dữ liệu và tương tác hệ thống đều đã được kiểm tra |

Không có loại coverage nào phù hợp cho mọi mục tiêu. Nên chọn loại đo dựa trên rủi ro, yêu cầu của dự án, khả năng công cụ và mức bằng chứng kiểm thử cần thiết.

## 3. Ví dụ: coverage cao nhưng vẫn thiếu kiểm thử

Xét hàm tính giá sau giảm:

~~~javascript
function finalPrice(price, discountPercent) {
  if (price < 0) {
    throw new RangeError("price must not be negative");
  }

  if (discountPercent > 0) {
    return price - price * discountPercent / 100;
  }

  return price;
}
~~~

Một test có thể gọi hàm với giá trị bình thường:

~~~javascript
import assert from "node:assert/strict";

assert.equal(finalPrice(100, 10), 90);
~~~

Test này chạy qua nhánh discountPercent lớn hơn 0. Nhưng chưa kiểm tra:

- Giá trị discountPercent bằng 0.
- Giá trị price âm.
- Discount lớn hơn 100.
- Đầu vào không phải số hoặc không hữu hạn.
- Hành vi tại các ranh giới nghiệp vụ.

Nếu chỉ nhìn line coverage, một số dòng có thể đã được chạy và tỷ lệ trông tương đối tốt. Nhưng các trường hợp quan trọng vẫn chưa có bằng chứng.

Có thể bổ sung test:

~~~javascript
assert.equal(finalPrice(100, 0), 100);
assert.throws(() => finalPrice(-1, 10), RangeError);
~~~

Sau đó cần xác định chính sách cho discountPercent. Nếu nghiệp vụ yêu cầu khoảng từ 0 đến 100, hàm cần xác thực giới hạn đó và test cho các giá trị biên 0, 100, nhỏ hơn 0 và lớn hơn 100.

Ví dụ này cho thấy coverage giúp chỉ ra nhánh chưa chạy, còn yêu cầu nghiệp vụ giúp xác định đầu vào nào cần kiểm tra và assertion nào cần có.

## 4. Cách tính và tổng hợp coverage

Công thức cơ bản của coverage là tỷ lệ phần tử được thực thi trên tổng phần tử thuộc phạm vi đo. Tuy nhiên, cách tổng hợp nhiều tệp hoặc module cần được hiểu rõ.

### 4.1. Tỷ lệ tổng thể không phải trung bình đơn giản của các tỷ lệ con

Giả sử có hai module:

| Module | Phần tử có thể thực thi | Phần tử đã thực thi | Coverage |
|---|---:|---:|---:|
| Module A | 900 | 810 | 90% |
| Module B | 100 | 50 | 50% |

Coverage tổng thể tính theo số phần tử:

\[
\frac{810+50}{900+100}\times100\%=86\%
\]

Nếu lấy trung bình cộng hai tỷ lệ:

\[
\frac{90\%+50\%}{2}=70\%
\]

Kết quả 70% không phản ánh đúng tỷ lệ tổng vì hai module có kích thước rất khác nhau. Khi tổng hợp, cần dùng số lượng phần tử đã thực thi và tổng số phần tử thuộc phạm vi đo, theo định nghĩa của công cụ.

### 4.2. Phân biệt coverage tổng và coverage mã mới

Coverage toàn repository phản ánh cả mã cũ và mã mới. Một codebase lớn có coverage cũ cao có thể che khuất việc PR mới bổ sung một module chưa có test.

Vì vậy, nên theo dõi ít nhất:

- Coverage tổng thể của repository.
- Coverage theo module hoặc thành phần quan trọng.
- Coverage của mã mới trong PR.
- Branch coverage của phần logic mới có nhiều quyết định.
- Danh sách dòng và nhánh chưa được bao phủ.

Coverage mã mới giúp nhóm cải thiện dần mà không buộc mọi PR phải xử lý toàn bộ nợ kiểm thử cũ. Tuy nhiên, khi sửa một vùng mã cũ có rủi ro cao, nhóm nên bổ sung test cho hành vi liên quan dù vùng đó không hoàn toàn là mã mới.

### 4.3. Mẫu số và phạm vi đo

Một tỷ lệ chỉ có ý nghĩa khi biết mẫu số được tính như thế nào. Công cụ có thể loại trừ:

- Mã sinh tự động.
- Tệp cấu hình hoặc tệp chỉ chứa khai báo.
- Mã test.
- Thư viện vendored.
- Migration hoặc script chỉ chạy trong một điều kiện đặc biệt.
- Nhánh không thể thực thi theo cấu hình build.

Mỗi exclusion làm thay đổi mẫu số. Nếu loại trừ tùy tiện các tệp coverage thấp, tỷ lệ sẽ tăng nhưng vùng mã chưa được kiểm thử vẫn tồn tại.

Danh sách loại trừ cần có lý do, phạm vi hẹp và người chịu trách nhiệm. Khi cấu trúc repository hoặc cách sinh mã thay đổi, cần rà soát lại exclusion.

## 5. Đọc báo cáo coverage

Báo cáo coverage có thể xuất dưới dạng bảng, HTML, XML, LCOV hoặc định dạng riêng của công cụ. Dù giao diện khác nhau, cần tập trung vào dữ liệu có thể giúp quyết định bổ sung test.

### 5.1. Các trường thường gặp

| Trường | Ý nghĩa |
|---|---|
| Files | Số tệp thuộc phạm vi đo |
| Lines found | Tổng dòng có thể thực thi |
| Lines hit | Số dòng đã được thực thi |
| Line coverage | Tỷ lệ dòng đã thực thi |
| Branches found | Tổng kết quả nhánh có thể thực thi |
| Branches hit | Số kết quả nhánh đã thực thi |
| Branch coverage | Tỷ lệ nhánh đã thực thi |
| Functions found/hit | Tổng hàm và số hàm đã được gọi |
| Uncovered lines | Các dòng chưa được chạy |
| Uncovered branches | Các nhánh chưa được đi qua |

Một số công cụ hiển thị ký hiệu hoặc màu sắc trên từng dòng để phân biệt dòng đã chạy, chưa chạy hoặc chỉ chạy một phần nhánh. Cần xem hướng dẫn của công cụ để hiểu chính xác ý nghĩa màu và ký hiệu.

### 5.2. Bắt đầu từ vùng chưa được bao phủ

Khi coverage thấp, không nên thêm test ngẫu nhiên. Hãy:

1. Xác định module hoặc tệp có coverage thấp.
2. Mở danh sách dòng và nhánh chưa được thực thi.
3. Tìm điều kiện nghiệp vụ hoặc đường lỗi tương ứng.
4. Xác định đầu vào có thể làm đi qua nhánh đó.
5. Viết test có assertion cho kết quả mong đợi.
6. Chạy lại test và xác nhận báo cáo thay đổi đúng vùng.

Nếu một nhánh không thể thực thi trong điều kiện hiện tại, cần xác minh xem đó là mã chết, điều kiện build, cấu hình môi trường hay một đường đi chỉ xuất hiện trong production. Không nên loại trừ nhánh trước khi hiểu nguyên nhân.

### 5.3. Đọc coverage cùng lịch sử thay đổi và lỗi

Coverage thấp ở một hàm ổn định, ít rủi ro có thể ít cấp bách hơn một hàm xử lý quyền truy cập vừa thay đổi và có nhiều nhánh chưa test.

Khi ưu tiên, có thể kết hợp:

- Coverage và branch coverage.
- Complexity của hàm hoặc module.
- Tần suất thay đổi.
- Lịch sử bug và sự cố.
- Mức độ nhạy cảm của dữ liệu.
- Tác động nghiệp vụ nếu hành vi sai.
- Khả năng tái hiện và kiểm thử.

Một vùng vừa phức tạp, thường xuyên thay đổi và có lịch sử lỗi xứng đáng được ưu tiên hơn chỉ dựa trên tỷ lệ coverage đơn lẻ.

## 6. Coverage không chứng minh điều gì?

Coverage là một phép đo hữu ích nhưng có giới hạn rõ ràng.

### 6.1. Không chứng minh test có assertion tốt

Test có thể gọi hàm mà không kiểm tra kết quả. Dòng mã được tính là đã chạy, nhưng test không phát hiện giá trị trả về sai.

~~~javascript
test("runs calculation", () => {
  finalPrice(100, 10);
});
~~~

Test tốt hơn cần xác minh hành vi:

~~~javascript
test("applies discount", () => {
  assert.equal(finalPrice(100, 10), 90);
});
~~~

### 6.2. Không chứng minh mọi đầu vào đã được thử

Một nhánh có thể được chạy với một giá trị thông thường nhưng chưa được thử với giá trị biên, giá trị rỗng, dữ liệu sai định dạng hoặc kích thước lớn.

Ví dụ, nhánh price > 0 đã được thực thi với price = 100, nhưng vẫn chưa biết hàm xử lý price rất lớn hoặc số thực có độ chính xác đặc biệt ra sao.

### 6.3. Không chứng minh hành vi nghiệp vụ đúng

Test có thể kiểm tra một kết quả đã được viết sai ngay từ đầu. Nếu expected value được tính bằng cách gọi lại cùng logic sai, test có thể vẫn thành công.

Giá trị mong đợi cần được xác định độc lập từ yêu cầu nghiệp vụ, ví dụ, ví dụ dữ liệu đã được xác nhận hoặc một oracle kiểm thử phù hợp.

### 6.4. Không chứng minh tích hợp và môi trường production hoạt động đúng

Unit test có thể bao phủ toàn bộ dòng trong một module nhưng chưa xác minh:

- Kết nối database và transaction.
- Quyền truy cập giữa các dịch vụ.
- Cấu hình môi trường.
- Timeout và retry.
- Hành vi đồng thời.
- Tải thực tế và giới hạn tài nguyên.
- Tương tác với hệ thống bên ngoài.

Các vấn đề này cần integration test, contract test, end-to-end test, kiểm thử hiệu năng hoặc quan sát runtime tùy rủi ro.

### 6.5. Không chứng minh không còn lỗi

Coverage cao không phải xác suất mã đúng. Coverage 100% không có nghĩa không còn lỗi; nó chỉ nói rằng mọi phần tử được công cụ tính trong phạm vi đo đã được thực thi ít nhất theo tiêu chí coverage đó.

Lỗi có thể tồn tại trong assertion sai, dữ liệu test thiếu, yêu cầu chưa được mô hình hóa, race condition, cấu hình triển khai hoặc một nhánh logic đã chạy nhưng kết quả chưa được kiểm tra đúng.

### 6.6. Không chứng minh chất lượng bảo mật

Một test có thể chạy qua dòng xử lý SQL hoặc xác thực nhưng không kiểm tra khả năng injection, truy cập chéo tenant hoặc rò rỉ dữ liệu. Coverage không thay thế SAST, SCA, DAST, secret scanning, threat modeling và review bảo mật.

## 7. Kết hợp coverage với các kỹ thuật kiểm thử khác

Coverage có giá trị nhất khi được dùng cùng kỹ thuật giúp đánh giá test có khả năng phát hiện lỗi.

### 7.1. Assertion và kiểm thử theo ví dụ

Mỗi test cần xác định rõ:

- Đầu vào.
- Trạng thái ban đầu.
- Hành động được thực hiện.
- Kết quả mong đợi.
- Tác dụng phụ hoặc trạng thái sau thao tác.

Test nên kiểm tra cả đường thành công và đường thất bại. Với API, cần xác minh status code, response body, dữ liệu lưu và quyền truy cập nếu phù hợp.

### 7.2. Boundary-value analysis

Nhiều lỗi xuất hiện tại ranh giới điều kiện. Nếu rule xử lý khoảng từ 0 đến 100, test nên kiểm tra giá trị ngay dưới, tại và ngay trên các ngưỡng.

Ví dụ:

| Điều kiện | Giá trị cần xem xét |
|---|---|
| Số lượng phải lớn hơn 0 | -1, 0, 1 |
| Phần trăm từ 0 đến 100 | -1, 0, 1, 99, 100, 101 |
| Hạn mức tối đa 20 | 19, 20, 21 |
| Chuỗi tối đa 255 ký tự | 254, 255, 256 |

Boundary-value analysis giúp chọn dữ liệu test có chủ đích. Coverage sau đó xác nhận các nhánh liên quan đã được thực thi, còn assertion xác minh kết quả.

### 7.3. Equivalence partitioning

Chia miền đầu vào thành các lớp có hành vi dự kiến tương tự, sau đó chọn đại diện từ mỗi lớp. Ví dụ, một trường tuổi có thể chia thành âm, dưới ngưỡng, trong khoảng hợp lệ và vượt ngưỡng.

Kỹ thuật này giảm số test cần thiết trong khi vẫn bao phủ các nhóm hành vi quan trọng. Nó không đảm bảo mọi giá trị trong lớp đều tương đương, nên cần xem xét thêm các trường hợp biên.

### 7.4. Mutation testing

Mutation testing tạo thay đổi nhỏ có chủ đích trong mã, chẳng hạn:

- Đổi toán tử lớn hơn thành lớn hơn hoặc bằng.
- Đổi true thành false.
- Bỏ một lời gọi hàm.
- Thay giá trị trả về.
- Bỏ một điều kiện.

Nếu test vẫn thành công sau mutation, có thể test chưa phát hiện thay đổi hành vi đó. Mutation score thường được tính theo tỷ lệ mutation bị test phát hiện trong số mutation được xem là có thể đánh giá.

Mutation testing tốn thời gian và cũng có giới hạn: có mutation tương đương về hành vi, mutation không thể kích hoạt hoặc kết quả cần đánh giá thủ công. Nó phù hợp để đánh giá sâu bộ test ở module quan trọng, không nhất thiết phải chạy trong mọi commit.

### 7.5. Property-based và fuzz testing

Property-based testing tạo nhiều dữ liệu đầu vào theo một mô hình, sau đó xác minh các tính chất phải luôn đúng. Fuzz testing tạo hoặc biến đổi đầu vào để tìm crash, hành vi bất thường và lỗi xử lý dữ liệu.

Coverage có thể giúp quan sát liệu các test sinh dữ liệu đã mở rộng đường thực thi hay chưa. Tuy nhiên, tăng coverage không tự chứng minh các tính chất được kiểm tra là đầy đủ. Cần định nghĩa invariant, oracle và giới hạn đầu vào rõ ràng.

## 8. Thu thập coverage trong commit, PR và CI

Coverage cần được gắn với đúng mã nguồn và test run để kết quả có thể truy xuất.

### 8.1. Khi lập trình

Lập trình viên có thể chạy test liên quan và xem coverage cục bộ để nhận ra nhánh vừa thêm chưa được kiểm tra. Không cần chạy toàn bộ test suite sau mọi thay đổi nhỏ nếu có thể bắt đầu bằng test mục tiêu, rồi mở rộng trước khi commit hoặc push.

Cấu hình local nên dùng cùng phạm vi và cách loại trừ với CI để tránh khác biệt khó giải thích.

### 8.2. Trước commit

Có thể chạy:

- Unit test cho module vừa thay đổi.
- Coverage cho tệp hoặc package liên quan.
- Branch coverage cho hàm có nhiều điều kiện.
- Lint và static analysis nếu phù hợp.

Kết quả cục bộ giúp lập trình viên bổ sung test khi ngữ cảnh thay đổi còn rõ.

### 8.3. Trong pull request

PR nên hiển thị coverage của mã mới hoặc phần mã thay đổi, cùng với báo cáo tổng thể khi cần. Một nhận xét hữu ích có thể cho biết:

- Coverage thay đổi bao nhiêu điểm phần trăm.
- Dòng hoặc nhánh nào mới chưa được bao phủ.
- Hàm hoặc module nào có branch coverage thấp.
- Test nào tạo ra dữ liệu coverage.
- Báo cáo thuộc commit SHA nào.

Nếu PR được cập nhật, báo cáo cũ không được dùng để đánh giá head commit mới.

### 8.4. Trong CI trên nhánh chính

CI chạy bộ test rộng hơn, thu thập coverage toàn hệ thống và lưu artifact theo build. Báo cáo cần giữ thông tin commit, phiên bản test runner, phiên bản công cụ coverage và cấu hình phạm vi.

Nếu coverage giảm sau merge, nhóm cần xác định nguyên nhân là mã mới chưa có test, thay đổi phạm vi đo, test không chạy hay artifact bị thiếu. Không nên lập tức quy kết là chất lượng mã giảm khi chưa xác minh dữ liệu.

### 8.5. Luồng thu thập và sử dụng coverage

~~~mermaid
flowchart TD
    A[Commit hoặc PR] --> B[Chạy test suite]
    B --> C[Coverage collector ghi nhận thực thi]
    C --> D[Tạo báo cáo coverage]
    D --> E[Kiểm tra commit và phạm vi đo]
    E --> F[Tính coverage tổng và mã mới]
    F --> G[Đối chiếu nhánh chưa được bao phủ]
    G --> H[Quality gate đánh giá điều kiện]
    H --> I[Hiển thị kết quả trên PR/CI]
    I --> J[Bổ sung test hoặc ghi nhận ngoại lệ]
    J --> B
~~~

## 9. Đưa coverage vào quality gate

Quality gate có thể dùng coverage như một điều kiện, nhưng cần chọn mục tiêu phù hợp với rủi ro và cách đo.

### 9.1. Gate theo mã mới

Với repository có nhiều nợ kiểm thử cũ, gate theo mã mới giúp kiểm soát thay đổi mà không buộc mọi PR sửa toàn bộ test suite.

Một chính sách minh họa có thể yêu cầu:

- Coverage của mã mới đạt mức tối thiểu do nhóm thống nhất.
- Các test bắt buộc đều thành công.
- Không có nhánh quan trọng mới bị bỏ qua mà không có giải thích.
- Các exclusion được phê duyệt và nằm trong phạm vi cho phép.

Không nên sao chép một ngưỡng chung cho mọi module. Mã xử lý thanh toán, phân quyền hoặc dữ liệu nhạy cảm có thể cần bằng chứng kiểm thử sâu hơn module chuyển đổi định dạng ít rủi ro.

### 9.2. Gate theo line và branch coverage

Line coverage có thể được dùng như một tín hiệu nền, trong khi branch coverage áp dụng cho module hoặc logic quan trọng. Nếu chỉ gate theo line coverage, một số nhánh thất bại có thể chưa được kiểm tra.

Cần xem xét chi phí chạy và khả năng công cụ. Nếu branch coverage không được hỗ trợ ổn định cho một ngôn ngữ, nhóm có thể dùng test mục tiêu hoặc một phương pháp khác để xác minh nhánh.

### 9.3. Không dùng coverage như điều kiện duy nhất

Một gate chỉ yêu cầu coverage đạt ngưỡng có thể khuyến khích thêm test hình thức. Nên kết hợp coverage với:

- Kết quả test và assertion.
- Finding về bug và security.
- Duplication và complexity của mã mới.
- Review thủ công ở vùng rủi ro.
- Các kiểm thử tích hợp cần thiết.

Gate cũng cần phân biệt lỗi test, thiếu báo cáo coverage và coverage thực sự không đạt. Nếu test runner thất bại nên chặn vì test không thành công; nếu artifact coverage bị thiếu thì trạng thái là lỗi dữ liệu hoặc lỗi pipeline, không phải tỷ lệ coverage bằng 0 một cách mặc định.

### 9.4. Baseline và ngoại lệ

Nếu một module cũ có coverage thấp, nhóm có thể ghi nhận baseline và yêu cầu các thay đổi mới không làm tình trạng xấu thêm. Khi có thời gian, ưu tiên tăng coverage ở các vùng có rủi ro cao hoặc thường xuyên thay đổi.

Ngoại lệ cần có:

- Module hoặc tệp được miễn.
- Lý do kỹ thuật.
- Phạm vi và thời hạn.
- Người chịu trách nhiệm.
- Điều kiện để xem xét lại.

Không nên loại trừ cả thư mục lớn chỉ để gate đạt. Ngoại lệ phải hẹp và có thể truy vết.

## 10. Những yếu tố làm báo cáo coverage sai lệch

Báo cáo coverage có thể không phản ánh đúng test run nếu cấu hình hoặc artifact không chính xác.

### 10.1. Mã nguồn và báo cáo không cùng revision

Nếu báo cáo được tạo từ commit A nhưng được tải lên cùng build commit B, số liệu có thể không khớp. CI cần gắn report với commit SHA và build ID, đồng thời từ chối kết quả không đúng revision.

### 10.2. Test không chạy hoặc chạy thiếu

Một pipeline có thể kết thúc bước build nhưng bỏ qua test do điều kiện cấu hình, test bị đánh dấu skip hoặc một package không được đưa vào lệnh chạy. Khi đó, coverage có thể thấp hoặc báo cáo thiếu.

Cần kiểm tra số test đã chạy, số test bị skip, số suite được phát hiện và exit code của test runner.

### 10.3. Source map và mã được biên dịch

Với TypeScript, JavaScript bundle hoặc các ngôn ngữ có bước biên dịch, coverage có thể được ghi nhận trên mã đã biên dịch. Source map giúp ánh xạ về mã gốc nhưng cấu hình sai có thể làm dòng báo cáo lệch vị trí hoặc không được tính.

Cần xác minh cấu hình source map, đường dẫn nguồn và phiên bản artifact.

### 10.4. Mã sinh tự động và thư viện ngoài

Mã generated hoặc vendored có thể làm mẫu số tăng lớn mà nhóm không trực tiếp kiểm soát. Có thể loại trừ theo chính sách, nhưng cần đảm bảo mã sinh tự động có quy trình kiểm tra tương ứng và exclusion không che mất mã ứng dụng.

### 10.5. Test chạy song song và ghi đè artifact

Nếu nhiều worker cùng ghi vào một file coverage mà không hợp nhất đúng cách, một phần dữ liệu có thể bị mất hoặc file cuối chỉ chứa kết quả của worker chạy sau.

Nên dùng artifact riêng theo worker rồi merge bằng công cụ hỗ trợ, hoặc cấu hình collector để ghi nhận dữ liệu song song an toàn.

### 10.6. Flaky test và môi trường không ổn định

Test không ổn định có thể khiến coverage dao động giữa các lần chạy. Cần theo dõi test fail ngẫu nhiên, dữ liệu phụ thuộc thời gian, mạng hoặc thứ tự chạy. Không nên dùng một báo cáo từ lần chạy không đáng tin làm căn cứ kết luận gate.

## 11. Ví dụ đọc kết quả coverage của một pull request

Giả sử PR bổ sung một module xử lý quyền truy cập. CI trả về:

| Chỉ số | Trước PR | Sau PR | Mục tiêu |
|---|---:|---:|---:|
| Line coverage toàn repository | 84% | 84% | Theo dõi xu hướng |
| Line coverage mã mới | — | 92% | Từ 85% |
| Branch coverage mã mới | — | 70% | Theo dõi, review nhánh quan trọng |
| Test pass rate | — | 100% | 100% |

Line coverage mã mới đạt mục tiêu, nhưng branch coverage là 70%. Nhóm cần xem các nhánh chưa chạy trong module quyền truy cập.

Giả sử báo cáo chỉ ra nhánh từ chối khi người dùng không thuộc tổ chức chưa được thực thi. Đây là trường hợp quan trọng vì thiếu test có thể che giấu lỗi truy cập chéo tenant.

Nhóm bổ sung test với người dùng thuộc tổ chức khác, xác minh API trả về trạng thái từ chối và không trả dữ liệu. Sau khi chạy lại, branch coverage tăng. Điều quan trọng là test mới xác minh chính sách quyền, không chỉ làm cho một nhánh chuyển sang màu đã được bao phủ.

Ví dụ này cho thấy coverage mã mới và branch coverage giúp phát hiện khoảng trống; bối cảnh nghiệp vụ giúp xác định nhánh nào có mức rủi ro cao; assertion xác nhận hành vi bảo mật thực sự.

## 12. Checklist sử dụng coverage có ý nghĩa

- [ ] Đã xác định loại coverage đang đo: line, statement, function, branch, condition hoặc tiêu chí khác.
- [ ] Đã hiểu cách công cụ xác định phần tử có thể thực thi và mẫu số.
- [ ] Báo cáo gắn với đúng commit, build và test run.
- [ ] Có theo dõi coverage tổng thể và coverage của mã mới.
- [ ] Các nhánh quan trọng và trường hợp biên được xem xét riêng.
- [ ] Test có assertion kiểm tra kết quả, lỗi và tác dụng phụ.
- [ ] Dữ liệu mong đợi được xác định độc lập với logic đang kiểm tra.
- [ ] Coverage được đọc cùng complexity, lịch sử lỗi và mức rủi ro.
- [ ] Các exclusion có lý do, phạm vi hẹp và người sở hữu.
- [ ] Test bị skip, flaky hoặc thiếu suite được nhận diện.
- [ ] Báo cáo từ worker song song được hợp nhất đúng cách.
- [ ] Quality gate phân biệt coverage không đạt với lỗi pipeline hoặc thiếu artifact.
- [ ] Ngưỡng được chọn theo loại module và rủi ro, không áp dụng máy móc.
- [ ] Mutation testing hoặc kỹ thuật bổ sung được cân nhắc cho module quan trọng.
- [ ] Coverage không được dùng như bằng chứng duy nhất rằng mã không còn lỗi.

Độ bao phủ kiểm thử cho biết những phần nào của mã đã được thực thi trong một lần chạy test. Line, statement, function, branch và condition coverage cung cấp các góc nhìn khác nhau về phạm vi thực thi; việc đọc đúng mẫu số và vùng chưa được bao phủ giúp nhóm chọn test cần bổ sung. Tuy nhiên, coverage không chứng minh assertion đúng, yêu cầu nghiệp vụ được đáp ứng, tích hợp hoạt động tốt hay hệ thống không còn lỗi. Khi kết hợp coverage với test có assertion, dữ liệu biên, mutation testing, review và kiểm tra tích hợp, nhóm có thể dùng chỉ số này như bằng chứng hữu ích để cải thiện từng commit và PR.

