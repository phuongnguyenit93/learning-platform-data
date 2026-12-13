# Độ bao phủ, mã trùng lặp và độ phức tạp

Trong kiểm tra chất lượng mã liên tục, coverage, duplication và complexity là ba nhóm chỉ số giúp nhóm nhìn thấy những khía cạnh khác nhau của mã nguồn. Coverage cho biết kiểm thử đã thực thi phần mã nào; duplication chỉ ra những đoạn mã lặp lại có thể làm tăng chi phí sửa đổi; complexity phản ánh độ phức tạp của luồng điều khiển hoặc mức nỗ lực cần thiết để hiểu và kiểm thử một đơn vị mã.

Không chỉ số nào tự mình chứng minh mã tốt hay xấu. Coverage cao vẫn có thể đi cùng test yếu, duplication thấp có thể đạt được bằng cách tạo abstraction khó hiểu, còn complexity cao đôi khi phản ánh quy tắc nghiệp vụ vốn phức tạp. Giá trị của các chỉ số nằm ở việc kết hợp chúng với diff, test, review, cảnh báo và bối cảnh nghiệp vụ để quyết định thay đổi nào cần được cải thiện.

## 1. Vai trò của ba nhóm chỉ số

Ba chỉ số trả lời ba câu hỏi khác nhau:

- **Coverage (độ bao phủ):** những phần nào của mã đã được test thực thi? Các nhánh quan trọng và trường hợp biên đã được kiểm tra chưa?
- **Duplication (mã trùng lặp):** có logic nào được viết lặp lại ở nhiều nơi, khiến một thay đổi phải sửa nhiều bản sao hoặc dễ tạo hành vi không nhất quán không?
- **Complexity (độ phức tạp):** một hàm hoặc module có quá nhiều nhánh, điều kiện lồng nhau hay phụ thuộc khiến việc hiểu, kiểm thử và sửa đổi trở nên khó khăn không?

Trong một nền tảng continuous inspection, các chỉ số này thường được thu thập từ kết quả phân tích trên commit, pull request (PR) và CI. Chúng có thể được hiển thị trong báo cáo, so sánh với baseline hoặc đưa vào quality gate để phát hiện thay đổi làm chất lượng mã mới suy giảm.

| Chỉ số | Tập trung vào | Câu hỏi khi review |
|---|---|---|
| Coverage | Mức độ thực thi của test | Đã kiểm tra các kết quả và nhánh quan trọng chưa? |
| Duplication | Logic hoặc cấu trúc mã lặp lại | Một thay đổi có cần sửa nhiều nơi giống nhau không? |
| Complexity | Số lượng và cấu trúc đường đi trong mã | Có thể hiểu và kiểm thử hàm này dễ dàng không? |

Các chỉ số cần được đọc cùng nhau. Một hàm phức tạp có coverage thấp là tín hiệu nên ưu tiên xem xét vì vừa khó hiểu vừa thiếu bằng chứng kiểm thử. Một hàm phức tạp nhưng được kiểm thử kỹ vẫn có thể cần refactor để giảm chi phí bảo trì. Một đoạn mã trùng lặp nằm trong hai nhánh có quy tắc nghiệp vụ khác nhau có thể được giữ riêng nếu việc hợp nhất tạo ra abstraction khó hiểu.

## 2. Coverage: đo phần mã được kiểm thử thực thi

Coverage là phép đo mức độ mã nguồn được thực thi trong một lần chạy test. Công cụ thường cài instrumentation hoặc thu thập dữ liệu từ runtime để ghi nhận dòng lệnh, câu lệnh, nhánh hoặc hàm nào đã được chạy.

Coverage giúp tìm vùng mã chưa có test hoặc test chưa đi qua những trường hợp quan trọng. Nó không đánh giá trực tiếp test có assertion đúng hay kết quả có đáp ứng yêu cầu nghiệp vụ hay không.

### 2.1. Các loại coverage phổ biến

| Loại coverage | Đo lường | Ví dụ |
|---|---|---|
| Line coverage | Tỷ lệ dòng mã có thể thực thi đã được chạy | Dòng tính tổng đã chạy ít nhất một lần |
| Statement coverage | Tỷ lệ câu lệnh được thực thi | Câu lệnh gán, gọi hàm hoặc return đã chạy |
| Function coverage | Tỷ lệ hàm được gọi trong test | Hàm validateInput có được gọi không |
| Branch coverage | Tỷ lệ nhánh quyết định đã được đi qua | Cả nhánh true và false của một điều kiện |
| Condition coverage | Tỷ lệ biểu thức điều kiện con nhận đủ giá trị true/false | Với biểu thức A && B, từng điều kiện A và B được đánh giá theo cả hai giá trị |

Cách công cụ định nghĩa và đếm từng loại có thể khác nhau theo ngôn ngữ, framework và bộ đo. Khi so sánh báo cáo, cần biết công cụ đang dùng loại coverage nào và mẫu số bao gồm những tệp nào.

**Line coverage** hữu ích để nhận diện vùng chưa được chạy, nhưng một dòng có thể chứa nhiều biểu thức hoặc quyết định. Việc chạy qua dòng đó không đảm bảo mọi nhánh bên trong đã được kiểm tra.

**Branch coverage** đi sâu hơn vì kiểm tra các kết quả của điều kiện. Với điều kiện if, test cần đi qua cả nhánh đúng và nhánh sai nếu cả hai đều có thể xảy ra.

**Condition coverage** có ích với biểu thức kết hợp nhiều điều kiện. Ví dụ isActive && hasPermission có hai điều kiện con; test cần xem xét từng điều kiện nhận cả true và false. Tuy nhiên, condition coverage riêng lẻ không nhất thiết chứng minh mọi tổ hợp điều kiện đã được chạy. Một số tiêu chuẩn kiểm thử yêu cầu tiêu chí mạnh hơn như modified condition/decision coverage (MC/DC), đặc biệt trong môi trường có yêu cầu an toàn nghiêm ngặt.

### 2.2. Cách tính coverage

Công thức tổng quát:

\[
\text{Coverage} =
\frac{\text{Số phần tử được thực thi}}
{\text{Tổng số phần tử có thể thực thi}}
\times 100\%
\]

Phần tử có thể là dòng, câu lệnh, hàm hoặc nhánh tùy loại coverage.

Ví dụ, một module có 80 dòng mã thực thi và test chạy qua 64 dòng:

\[
\text{Line coverage} = \frac{64}{80}\times 100\% = 80\%
\]

Con số 80% chỉ cho biết tỷ lệ dòng đã chạy theo cách công cụ đo. Nó không có nghĩa 80% yêu cầu nghiệp vụ đã được xác minh hoặc xác suất còn lỗi chỉ là 20%.

Với branch coverage, nếu công cụ ghi nhận 16 kết quả nhánh có thể thực thi và test đã đi qua 12 kết quả:

\[
\text{Branch coverage} = \frac{12}{16}\times 100\% = 75\%
\]

Một báo cáo tốt cần chỉ rõ nhánh nào chưa được chạy để người phát triển có thể bổ sung test đúng chỗ.

### 2.3. Ví dụ: line coverage cao nhưng thiếu nhánh

Xét hàm tính phí sau ưu đãi:

~~~javascript
function calculateFee(amount, isMember) {
  if (amount <= 0) {
    throw new RangeError("amount must be positive");
  }

  if (isMember) {
    return amount * 0.9;
  }

  return amount;
}
~~~

Nếu test chỉ gọi hàm với khách hàng thành viên và khách hàng thông thường:

~~~javascript
import assert from "node:assert/strict";

assert.equal(calculateFee(100, true), 90);
assert.equal(calculateFee(100, false), 100);
~~~

Các test đã đi qua hai kết quả của điều kiện isMember, nhưng chưa đi vào nhánh amount <= 0. Dòng ném lỗi chưa được thực thi và trường hợp đầu vào không hợp lệ chưa được xác minh.

Có thể bổ sung:

~~~javascript
assert.throws(
  () => calculateFee(0, false),
  RangeError
);
~~~

Test bổ sung kiểm tra nhánh đầu vào không hợp lệ. Khi đọc báo cáo, hãy xem danh sách nhánh chưa được bao phủ và câu hỏi nghiệp vụ tương ứng, thay vì chỉ nhìn tỷ lệ tổng.

### 2.4. Coverage không đo chất lượng assertion

Một test có thể gọi hàm, đi qua mọi dòng và không kiểm tra kết quả:

~~~javascript
test("calls calculateFee", () => {
  calculateFee(100, true);
});
~~~

Test trên có thể tăng coverage nhưng không phát hiện hàm trả về kết quả sai. Test có assertion rõ ràng hơn:

~~~javascript
test("applies member discount", () => {
  assert.equal(calculateFee(100, true), 90);
});
~~~

Ngoài assertion, chất lượng test còn phụ thuộc vào:

- Dữ liệu đầu vào có đại diện cho trường hợp thực tế và trường hợp biên không.
- Kết quả mong đợi có được xác định độc lập với logic đang kiểm tra không.
- Test có xác minh lỗi, tác dụng phụ và trạng thái sau thao tác không.
- Test có ổn định, lặp lại được và không phụ thuộc thứ tự chạy không.
- Các test tích hợp có kiểm tra tương tác giữa module và hệ thống ngoài không.

Mutation testing là một kỹ thuật bổ sung: công cụ cố ý tạo biến thể nhỏ trong mã, chẳng hạn đổi điều kiện hoặc toán tử, rồi kiểm tra test có phát hiện được thay đổi hay không. Nếu nhiều biến thể vẫn vượt qua test, bộ test có thể thiếu assertion hữu ích. Mutation score cũng có giới hạn và cần được đọc theo loại mutation, không thay thế review.

### 2.5. Phạm vi đo và các trường hợp loại trừ

Trước khi đặt mục tiêu coverage, nhóm cần xác định:

- Chỉ đo mã ứng dụng hay cả mã test, mã sinh tự động và thư viện vendored.
- Có loại trừ adapter, migration, generated code hoặc phần không thể kiểm thử tự động không.
- Báo cáo gộp theo toàn repository, module hay chỉ mã mới trong PR.
- Test unit, integration, E2E và test chuyên biệt được kết hợp như thế nào.
- Báo cáo có được gắn với đúng commit và đúng phiên bản artifact không.

Không nên loại trừ mã chỉ để tăng tỷ lệ. Mỗi exclusion cần có lý do và phạm vi rõ ràng; khi cấu trúc mã thay đổi, cần xem xét lại.

## 3. Duplication: nhận diện mã trùng lặp

Duplication mô tả những đoạn mã có cấu trúc hoặc nội dung giống nhau theo tiêu chí của công cụ. Mã trùng lặp thường xuất hiện khi cùng một quy tắc được sao chép sang nhiều hàm, module hoặc dịch vụ.

Vấn đề không nằm ở việc hai đoạn mã có vài dòng giống nhau. Rủi ro lớn xuất hiện khi cùng một hành vi nghiệp vụ được triển khai ở nhiều nơi và các bản sao dần khác nhau theo thời gian.

### 3.1. Các dạng clone code

Một số công cụ phân loại đoạn mã trùng lặp thành các dạng:

- **Clone loại 1:** hai đoạn giống hệt nhau, có thể khác khoảng trắng hoặc chú thích.
- **Clone loại 2:** cấu trúc giống nhau nhưng tên biến, tên hàm hoặc hằng số khác nhau.
- **Clone loại 3:** hai đoạn có cấu trúc tương tự nhưng đã thêm, xóa hoặc thay đổi một số câu lệnh.
- **Clone ngữ nghĩa:** hai đoạn có thể khác cách viết nhưng thực hiện cùng một ý nghĩa. Dạng này khó nhận diện tự động và thường cần phân tích hoặc review sâu hơn.

Công cụ có thể dùng token, cây cú pháp trừu tượng (AST), fingerprint hoặc các kỹ thuật khác để phát hiện clone. Vì vậy, kết quả và ngưỡng phát hiện giữa các công cụ không hoàn toàn tương đương.

### 3.2. Vì sao duplication làm tăng chi phí bảo trì?

Giả sử logic xác thực dữ liệu được sao chép trong ba API. Khi chính sách thay đổi, lập trình viên phải tìm và sửa cả ba nơi. Nếu chỉ cập nhật hai nơi, hệ thống có thể tạo ra hành vi không nhất quán.

Các hệ quả thường gặp:

- **Sửa thiếu:** một bản sao không được cập nhật nên tiếp tục xử lý theo quy tắc cũ.
- **Test bị lặp:** cùng một hành vi phải được xác minh ở nhiều vị trí.
- **Lệch hành vi:** các bản sao dần có thêm điều kiện hoặc cách xử lý lỗi khác nhau.
- **Khó tìm nguồn sự thật:** người phát triển không biết đoạn nào là logic chuẩn.
- **Tăng chi phí review:** người review phải kiểm tra nhiều bản sao và xác định chúng có còn tương đương không.

Duplication cũng có thể làm tăng kích thước mã và khiến thay đổi đơn giản cần nhiều thao tác hơn. Tuy nhiên, không phải đoạn mã giống nhau nào cũng nên hợp nhất.

### 3.3. Cách đo duplication

Một cách biểu diễn phổ biến là tỷ lệ dòng mã trùng lặp:

\[
\text{Duplication rate} =
\frac{\text{Số dòng được phân loại là trùng lặp}}
{\text{Tổng số dòng thuộc phạm vi đo}}
\times 100\%
\]

Ví dụ, trong phạm vi 2.000 dòng mã, công cụ đánh dấu 120 dòng nằm trong các khối trùng lặp:

\[
\text{Duplication rate} = \frac{120}{2000}\times100\% = 6\%
\]

Công cụ có thể tính theo block, token, statement hoặc dòng. Một số công cụ không đưa các đoạn quá ngắn, comment hoặc generated code vào phép đo. Do đó, cần xem định nghĩa metric của công cụ trước khi so sánh các báo cáo.

Ngoài tỷ lệ, nên xem:

- Số khối trùng lặp mới được tạo trong PR.
- Tổng số dòng trùng lặp mới.
- Các module hoặc thành phần có nhiều clone.
- Độ phân tán của một nhóm logic giống nhau.
- Khối mã có liên quan đến xử lý bảo mật, quyền truy cập hoặc quy tắc nghiệp vụ quan trọng.

### 3.4. Ví dụ: trùng lặp logic xác thực

Hai API có thể cùng kiểm tra địa chỉ email:

~~~javascript
function createAccount(email) {
  if (!email || !email.includes("@")) {
    throw new Error("Invalid email");
  }

  return saveAccount(email);
}

function inviteMember(email) {
  if (!email || !email.includes("@")) {
    throw new Error("Invalid email");
  }

  return sendInvitation(email);
}
~~~

Nếu quy tắc xác thực thay đổi, nhóm phải cập nhật cả hai nơi. Có thể tách quy tắc dùng chung:

~~~javascript
function validateEmail(email) {
  if (!email || !email.includes("@")) {
    throw new Error("Invalid email");
  }
}

function createAccount(email) {
  validateEmail(email);
  return saveAccount(email);
}

function inviteMember(email) {
  validateEmail(email);
  return sendInvitation(email);
}
~~~

Ví dụ này phù hợp vì hai API dùng cùng một quy tắc đầu vào. Trong hệ thống thật, validation email có thể cần chuẩn hóa, kiểm tra định dạng theo chính sách và xử lý lỗi có cấu trúc; việc trích xuất nên giữ nguyên hợp đồng hành vi của hai API.

### 3.5. Khi nào nên giữ mã tương tự?

Không phải lúc nào cũng nên tạo abstraction chung. Có thể giữ hai đoạn mã riêng khi:

- Chúng chỉ giống nhau về cú pháp nhưng khác ý nghĩa nghiệp vụ.
- Hai module có vòng đời thay đổi độc lập.
- Việc hợp nhất tạo dependency không phù hợp giữa các tầng hoặc bounded context.
- Abstraction chung có quá nhiều tham số hoặc nhánh để phục vụ những trường hợp khác nhau.
- Đoạn mã rất nhỏ, ổn định và việc trích xuất làm giảm khả năng đọc.

Nguyên tắc là tìm sự trùng lặp về **ý nghĩa và lý do thay đổi**, không chỉ tìm các dòng giống nhau. Nếu hai đoạn mã có thể cần thay đổi vì cùng một quy tắc, chia sẻ logic thường có lợi. Nếu chúng chỉ tình cờ giống nhau ở hiện tại, ép dùng chung có thể làm thiết kế khó bảo trì hơn.

## 4. Complexity: đo độ phức tạp của mã

Complexity phản ánh số lượng đường đi, điều kiện hoặc mức độ lồng nhau mà người phát triển phải hiểu khi đọc và kiểm thử mã. Một hàm càng có nhiều nhánh và trạng thái, việc bao phủ mọi trường hợp càng tốn công.

Có nhiều cách đo complexity. Hai nhóm phổ biến là cyclomatic complexity và cognitive complexity.

### 4.1. Cyclomatic complexity

Cyclomatic complexity đo số đường đi độc lập trong luồng điều khiển của chương trình. Với một đồ thị điều khiển, công thức tổng quát là:

\[
M = E - N + 2P
\]

Trong đó:

- \(E\) là số cạnh trong đồ thị điều khiển.
- \(N\) là số nút trong đồ thị.
- \(P\) là số thành phần liên thông.

Với một hàm hoặc đồ thị liên thông đơn giản, có thể ước lượng:

\[
M \approx D + 1
\]

Trong đó \(D\) là số điểm quyết định như if, for, while, case, catch hoặc toán tử điều kiện theo cách công cụ định nghĩa.

Ví dụ:

~~~javascript
function shippingFee(weight) {
  if (weight <= 0) {
    throw new RangeError("Invalid weight");
  }

  if (weight > 20) {
    return 100;
  }

  return 30;
}
~~~

Có hai điểm quyết định trong ví dụ, nên cyclomatic complexity theo cách đếm đơn giản là 3. Có ba đường đi chính cần xem xét: trọng lượng không hợp lệ, trọng lượng lớn hơn 20 và trọng lượng hợp lệ không vượt 20.

Cyclomatic complexity có thể gợi ý số test cần thiết để đi qua các đường điều khiển cơ bản. Tuy nhiên, nó không tự động xác định số test tối thiểu cho mọi tiêu chí kiểm thử, vì dữ liệu, điều kiện kết hợp và trạng thái bên ngoài có thể làm số trường hợp thực tế lớn hơn.

Cách công cụ đếm toán tử logic, nhánh switch, exception handler và cấu trúc ngôn ngữ có thể khác nhau. Khi đặt ngưỡng, nhóm cần dùng định nghĩa của công cụ đang chạy.

### 4.2. Cognitive complexity

Cognitive complexity hướng đến mức nỗ lực mà người đọc cần để hiểu luồng mã. Ngoài số điểm quyết định, nó chú ý đến cấu trúc lồng nhau và những bước nhảy làm gián đoạn luồng đọc.

Ví dụ:

~~~javascript
function canMerge(pullRequest, user) {
  if (pullRequest.isOpen) {
    if (pullRequest.ciPassed) {
      if (user.role === "maintainer") {
        return true;
      }
    }
  }

  return false;
}
~~~

Các điều kiện lồng nhau buộc người đọc phải giữ nhiều giả định cùng lúc. Có thể viết lại bằng guard clause:

~~~javascript
function canMerge(pullRequest, user) {
  if (!pullRequest.isOpen) return false;
  if (!pullRequest.ciPassed) return false;
  if (user.role !== "maintainer") return false;

  return true;
}
~~~

Hai cách viết có thể có cyclomatic complexity tương đương vì vẫn có cùng số quyết định. Tuy nhiên, cách dùng guard clause giảm nesting và có thể làm luồng đọc rõ hơn, nên cognitive complexity theo một số mô hình sẽ thấp hơn.

Cognitive complexity phụ thuộc quy tắc của công cụ và vẫn là phép đo gần đúng. Một hàm có điểm thấp chưa chắc dễ hiểu nếu tên biến mơ hồ, abstraction khó hiểu hoặc logic nghiệp vụ không được giải thích.

### 4.3. Complexity không chỉ nằm ở một hàm

Độ phức tạp có thể xuất hiện ở nhiều cấp:

- **Function/method complexity:** nhiều nhánh, điều kiện và xử lý ngoại lệ trong một hàm.
- **Class/module complexity:** một thành phần có quá nhiều trách nhiệm hoặc phụ thuộc.
- **Dependency complexity:** module phụ thuộc vào nhiều thành phần, tạo thay đổi dây chuyền.
- **Domain complexity:** bản thân quy tắc nghiệp vụ có nhiều trạng thái, điều kiện và ngoại lệ.
- **Concurrency complexity:** hành vi phụ thuộc thứ tự thực thi, khóa, retry hoặc sự kiện đồng thời.

Các metric phổ biến thường đo một phần của vấn đề, nhất là cấu trúc luồng điều khiển. Review kiến trúc và hiểu biết nghiệp vụ vẫn cần thiết để đánh giá dependency và domain complexity.

### 4.4. Dấu hiệu nên xem xét refactor

Một hàm có complexity cao đáng được xem xét khi đi cùng một hoặc nhiều dấu hiệu:

- Khó giải thích ngắn gọn hàm đang chịu trách nhiệm gì.
- Có nhiều điều kiện lồng nhau hoặc nhánh xử lý lỗi khó theo dõi.
- Một thay đổi nhỏ buộc phải sửa nhiều nhánh không liên quan.
- Test cần nhiều dữ liệu và setup phức tạp để đạt coverage.
- Có nhiều biến trạng thái được cập nhật ở nhiều vị trí.
- Hàm vừa xử lý nghiệp vụ, truy cập dữ liệu, ghi log và định dạng kết quả.
- Người review thường xuyên bỏ sót trường hợp biên.

Không nên refactor chỉ để giảm một con số. Hãy tìm nguyên nhân: hàm đang làm quá nhiều việc, điều kiện có thể được đặt tên, trạng thái có thể được mô hình hóa rõ hơn hay một quy tắc có thể tách thành thành phần độc lập.

## 5. So sánh và đọc ba chỉ số cùng nhau

| Tình huống | Coverage | Duplication | Complexity | Hướng xem xét |
|---|---|---|---|---|
| Hàm mới có nhiều nhánh và ít test | Thấp | Thấp | Cao | Bổ sung test theo nhánh, sau đó xem xét chia nhỏ trách nhiệm |
| Nhiều API lặp lại cùng quy tắc | Có thể cao hoặc thấp | Cao | Có thể thấp | Kiểm tra xem có cùng lý do thay đổi để trích xuất logic chung không |
| Hàm đơn giản nhưng chưa có test | Thấp | Thấp | Thấp | Bổ sung test cho hành vi và trường hợp biên |
| Module có nhiều clone và nhiều nhánh | Không quyết định | Cao | Cao | Xác định ranh giới module và quy tắc chung trước khi refactor |
| Chỉ số tổng thể tốt nhưng lỗi production vẫn lặp lại | Có thể cao | Có thể thấp | Có thể thấp | Xem chất lượng assertion, dữ liệu test, yêu cầu nghiệp vụ và test tích hợp |

Một ví dụ về cách đọc kết quả:

- Coverage tăng nhưng số lỗi nghiệp vụ không giảm: xem lại assertion, test biên và mức độ đại diện của dữ liệu.
- Duplication giảm nhưng complexity tăng mạnh: abstraction mới có thể đang gom quá nhiều trường hợp khác nhau.
- Complexity giảm nhưng coverage cũng giảm: refactor có thể đã làm mất test hoặc thay đổi cách đo; cần kiểm tra lại phạm vi và hành vi.
- Coverage thấp ở một hàm complexity cao: ưu tiên vì nhiều đường đi chưa có bằng chứng kiểm thử.
- Duplication mới xuất hiện ở mã xử lý quyền hoặc bảo mật: xem xét sớm vì sửa thiếu một bản sao có thể tạo ra hành vi không nhất quán.

Các chỉ số nên giúp nhóm đặt câu hỏi đúng. Không nên cộng chúng thành một điểm tổng hợp duy nhất nếu không có mô hình trọng số và mục đích rõ ràng.

## 6. Dùng các chỉ số trong commit, PR và CI

Đặt phép đo ở đúng giai đoạn giúp phản hồi nhanh mà không làm pipeline trở nên quá nặng.

| Giai đoạn | Phép đo phù hợp | Mục đích |
|---|---|---|
| Khi lập trình | Coverage cục bộ của test liên quan, cảnh báo complexity từ IDE/linter | Nhận biết hàm khó kiểm thử ngay trong ngữ cảnh sửa |
| Trước commit | Test nhanh và phân tích các tệp thay đổi | Phát hiện thiếu test hoặc cấu trúc đáng chú ý trước khi chia sẻ |
| PR | Coverage trên mã mới, duplication mới, complexity của hàm thay đổi | Đánh giá tác động của diff trước merge |
| CI nhánh chính | Coverage và duplication toàn hệ thống, xu hướng complexity | Theo dõi baseline và phát hiện chất lượng suy giảm |
| Theo lịch | Phân tích đầy đủ, báo cáo theo module và xu hướng dài hạn | Lập kế hoạch cải thiện nợ kỹ thuật |

PR thường là điểm phù hợp để áp dụng điều kiện cho **mã mới**. Với hệ thống có nhiều nợ cũ, yêu cầu mọi thay đổi phải làm sạch toàn bộ duplication hoặc complexity cũ có thể khiến nhóm khó tiến hành cải tiến từng bước.

### 6.1. Quality gate cho mã mới

Một quality gate có thể kết hợp các điều kiện như:

- Coverage của mã mới đạt mục tiêu do nhóm lựa chọn.
- Không có khối duplication mới vượt tiêu chí đã thống nhất.
- Không có hàm mới vượt ngưỡng complexity cần review bắt buộc.
- Test bắt buộc phải thành công.
- Những ngoại lệ đã được ghi nhận có lý do và người chịu trách nhiệm.

Các ngưỡng phải dựa trên ngôn ngữ, framework, độ rủi ro, loại module và khả năng kiểm thử của dự án. Không có một ngưỡng coverage, duplication hoặc complexity duy nhất phù hợp cho mọi hệ thống.

Một quality gate tốt cần chỉ rõ điều kiện nào không đạt, tệp hoặc hàm liên quan, kết quả đo và hướng xử lý. Nếu chỉ trả trạng thái đỏ, người phát triển phải tự tìm nguyên nhân và dễ mất niềm tin vào gate.

### 6.2. Baseline và xu hướng

Với repository đã có nhiều mã cũ, hãy ghi nhận baseline để phân biệt vấn đề tồn tại từ trước và vấn đề mới do PR tạo ra.

- Áp dụng tiêu chí chặt cho mã mới hoặc mã được thay đổi.
- Theo dõi tổng thể để không bỏ quên nợ chất lượng cũ.
- Ưu tiên xử lý module có rủi ro cao, thay đổi thường xuyên hoặc gây lỗi lặp lại.
- Đánh giá lại baseline khi công cụ, rule hoặc phạm vi đo thay đổi.
- Ghi rõ thay đổi metric do refactor, do loại trừ tệp hay do thay đổi cấu hình đo.

Baseline không phải lý do để bỏ qua một vấn đề cũ. Khi một module cũ được sửa hoặc trở thành điểm nóng về lỗi, nhóm có thể đưa phần đó vào phạm vi cải thiện.

## 7. Chọn mục tiêu và ngưỡng có ý nghĩa

Một mục tiêu tốt phải gắn với quyết định mà nhóm muốn cải thiện.

### 7.1. Mục tiêu coverage

Thay vì chỉ đặt mục tiêu tổng coverage, hãy xác định:

- Các module quan trọng cần test ở mức nào.
- Các nhánh xử lý tiền, quyền truy cập, dữ liệu và lỗi có được bao phủ không.
- Mã mới có test cho trường hợp thành công, thất bại và biên không.
- Test có assertion kiểm tra kết quả và tác dụng phụ không.
- Khu vực nào cần kiểm thử tích hợp hoặc kiểm thử đặc biệt.

Coverage tổng thể có thể che khuất một module quan trọng chưa được kiểm thử. Có thể theo dõi cả chỉ số tổng và chỉ số theo module hoặc mã mới.

### 7.2. Mục tiêu duplication

Không chỉ đặt mục tiêu giảm tỷ lệ. Cần xác định:

- Khối trùng lặp mới có chứa quy tắc nghiệp vụ quan trọng không.
- Các bản sao có cùng lý do thay đổi không.
- Việc trích xuất có tạo ra abstraction rõ ràng không.
- Mã được sinh tự động hoặc mã từ bên thứ ba có được xử lý theo chính sách riêng không.
- Duplication giảm có đi cùng khả năng đọc và kiểm thử tốt hơn không.

Một số đoạn mã boilerplate có thể được sinh theo mẫu và không đáng để trừu tượng hóa. Một đoạn kiểm tra phân quyền bị sao chép lại có thể đáng lo hơn nhiều so với vài dòng định dạng dữ liệu giống nhau.

### 7.3. Mục tiêu complexity

Ngưỡng complexity nên được dùng làm tín hiệu yêu cầu xem xét. Nhóm có thể đặt ngưỡng cảnh báo cho hàm mới và ngưỡng cao hơn yêu cầu review bổ sung. Nhưng trước khi tách hàm, cần xem xét liệu các phần được tách có còn thể hiện cùng một trách nhiệm hay không.

Cần kết hợp complexity với:

- Kích thước hàm và số lượng tham số.
- Số trách nhiệm của module.
- Mức độ lồng nhau.
- Khả năng đặt tên cho các điều kiện nghiệp vụ.
- Độ khó tạo test độc lập.
- Tần suất thay đổi và lịch sử lỗi.

### 7.4. Tránh tối ưu chỉ số một cách máy móc

| Cách tối ưu sai | Vấn đề phát sinh | Cách đánh giá tốt hơn |
|---|---|---|
| Thêm test chỉ để chạy qua dòng mã | Coverage tăng nhưng không kiểm tra hành vi | Yêu cầu assertion có ý nghĩa và test biên |
| Sao chép mã để tránh một abstraction khó dùng | Duplication tăng và quy tắc dễ lệch | Xác định cùng lý do thay đổi trước khi trích xuất |
| Chia hàm thành nhiều hàm nhỏ chỉ để hạ complexity | Logic bị phân mảnh và tên hàm không rõ | Đánh giá trách nhiệm và luồng đọc tổng thể |
| Loại trừ tệp có coverage thấp | Tỷ lệ đẹp hơn nhưng vùng rủi ro biến mất khỏi báo cáo | Duy trì danh sách loại trừ có lý do và review |
| Chỉ đo toàn repository | Chất lượng mã mới có thể xấu đi mà tổng thể vẫn đẹp | Đo cả mã mới và baseline |
| Đặt một ngưỡng cho mọi ngôn ngữ | Metric không tương đương giữa công cụ và ngôn ngữ | Hiệu chỉnh theo công nghệ và rủi ro |

## 8. Quy trình xử lý khi một chỉ số không đạt

Khi quality gate báo lỗi, người phát triển nên xử lý theo trình tự:

1. **Xem phạm vi đo:** xác nhận commit, tệp, module và cấu hình công cụ.
2. **Đọc bằng chứng:** tìm dòng chưa được test, khối duplication hoặc hàm có complexity cao.
3. **Xác định nguyên nhân:** thiếu test, logic bị sao chép, trách nhiệm quá rộng hay metric bị ảnh hưởng bởi mã sinh tự động.
4. **Chọn hành động:** bổ sung test, trích xuất logic chung, chia nhỏ trách nhiệm hoặc ghi nhận ngoại lệ có kiểm soát.
5. **Chạy lại phép đo:** xác nhận hành vi không đổi ngoài dự kiến và chỉ số được cải thiện đúng nguyên nhân.
6. **Ghi nhận quyết định:** lưu lý do chấp nhận ngoại lệ hoặc việc chuyển nợ kỹ thuật sang công việc tiếp theo.

Không phải mọi cảnh báo đều cần chặn merge. Một hàm complexity cao trong khu vực rủi ro lớn có thể cần sửa trước; một đoạn mã tương tự trong hai module độc lập có thể được giữ riêng nếu abstraction chung làm tăng coupling. Quyết định cần có bằng chứng và người chịu trách nhiệm.

## 9. Ví dụ kết hợp ba chỉ số trong một pull request

Giả sử PR bổ sung chức năng phân loại mức độ cảnh báo theo điểm số. Sau phân tích, CI báo:

- Coverage của mã mới thấp vì chưa kiểm tra trường hợp điểm ở đúng ngưỡng.
- Một đoạn điều kiện phân loại bị sao chép trong hai API.
- Hàm phân loại có nhiều điều kiện lồng nhau.

Nhóm có thể xử lý theo các bước:

**Bước 1 — Bổ sung test theo ranh giới.**

~~~javascript
function severity(score) {
  if (score >= 90) return "critical";
  if (score >= 70) return "high";
  if (score >= 40) return "medium";
  return "low";
}
~~~

Test cần kiểm tra ngay dưới ngưỡng, đúng ngưỡng và ngay trên ngưỡng:

~~~javascript
import assert from "node:assert/strict";

assert.equal(severity(39), "low");
assert.equal(severity(40), "medium");
assert.equal(severity(69), "medium");
assert.equal(severity(70), "high");
assert.equal(severity(89), "high");
assert.equal(severity(90), "critical");
~~~

Những test này giúp kiểm tra chính xác ranh giới nghiệp vụ. Nếu hàm còn xử lý giá trị âm, null hoặc không phải số, cần bổ sung test và quy định rõ hành vi mong đợi.

**Bước 2 — Xác định duplication có cùng ý nghĩa không.**

Nếu hai API đang dùng cùng một quy tắc severity, có thể trích xuất hàm severity vào module dùng chung. Nếu mỗi API có chính sách phân loại khác nhau, cần giữ tên và hợp đồng riêng để tránh vô tình hợp nhất quy tắc.

**Bước 3 — Xem xét complexity.**

Nếu hàm phân loại tiếp tục có nhiều nhánh do cấu hình theo khách hàng hoặc loại cảnh báo, nhóm có thể chuyển ngưỡng thành cấu hình dữ liệu có kiểm tra hợp lệ. Cách làm này chỉ phù hợp khi các ngưỡng thực sự là dữ liệu cấu hình; không nên tạo một bộ máy quy tắc tổng quát chỉ để giảm điểm complexity.

**Bước 4 — Chạy lại CI.**

Đọc báo cáo coverage, duplication và complexity sau thay đổi. Kiểm tra test có assertion đúng, đoạn mã chung có giữ cùng hành vi và hàm mới có dễ hiểu hơn không. Kết quả đạt gate là tín hiệu tốt, nhưng review vẫn cần xác nhận quy tắc nghiệp vụ và các trường hợp chưa được đo.

## 10. Theo dõi chất lượng theo thời gian

Một lần đo chỉ phản ánh trạng thái tại một commit. Xu hướng qua nhiều lần thay đổi giúp nhóm đánh giá liệu chất lượng có đang được cải thiện.

Có thể theo dõi:

- Coverage của mã mới và coverage theo module.
- Số nhánh quan trọng chưa có test.
- Duplication mới, tổng duplication và khu vực tập trung clone.
- Số hàm vượt ngưỡng complexity và xu hướng theo thời gian.
- Tỷ lệ PR phải sửa lại do test thiếu hoặc cảnh báo chất lượng.
- Lỗi production liên quan đến module có metric xấu.
- Thời gian phản hồi của công cụ và tỷ lệ cảnh báo bị bỏ qua.

Nên kết hợp metric kỹ thuật với dữ liệu vận hành như tần suất thay đổi, lịch sử lỗi và thời gian khôi phục. Một module có complexity cao nhưng hiếm khi thay đổi và ít lỗi có thể có mức ưu tiên thấp hơn module vừa phức tạp vừa thường xuyên gây sự cố.

Không dùng các chỉ số này để xếp hạng cá nhân. Chúng phản ánh đặc điểm của mã, phạm vi đo và hệ thống test; dùng chúng như mục tiêu năng suất cá nhân có thể khuyến khích viết test hình thức, chia hàm máy móc hoặc né tránh thay đổi khó.

## 11. Checklist sử dụng coverage, duplication và complexity

- [ ] Đã xác định rõ loại coverage và phạm vi mã được tính.
- [ ] Test bao phủ nhánh quan trọng, trường hợp biên và hành vi lỗi.
- [ ] Assertion xác minh kết quả, trạng thái và tác dụng phụ.
- [ ] Các exclusion có lý do, phạm vi và người chịu trách nhiệm.
- [ ] Duplication được xem xét theo block và ý nghĩa nghiệp vụ.
- [ ] Chỉ trích xuất mã khi các đoạn có cùng lý do thay đổi và abstraction dễ hiểu.
- [ ] Complexity được đo theo định nghĩa rõ ràng của công cụ.
- [ ] Hàm phức tạp được xem xét về nesting, trách nhiệm và khả năng kiểm thử.
- [ ] PR được đo trên mã mới và so sánh với baseline.
- [ ] Quality gate nêu rõ điều kiện không đạt và bằng chứng liên quan.
- [ ] Ngoại lệ có lý do, người sở hữu và thời hạn xem xét lại.
- [ ] Metric được theo dõi theo module và xu hướng, không dùng riêng lẻ để đánh giá cá nhân.
- [ ] Kết quả metric được đối chiếu với lỗi thực tế và phản hồi từ review.

Coverage, duplication và complexity giúp nhóm quan sát ba mặt quan trọng của chất lượng mã: bằng chứng kiểm thử, mức lặp lại của logic và độ khó hiểu của luồng xử lý. Khi đo đúng phạm vi, đọc kết quả trong bối cảnh và áp dụng quality gate chủ yếu cho mã mới, nhóm có thể cải thiện từng PR mà không bị tê liệt bởi nợ kỹ thuật cũ. Mục tiêu cuối cùng là mã dễ kiểm thử, dễ thay đổi và có hành vi đáng tin cậy; các chỉ số chỉ có ý nghĩa khi hỗ trợ đạt được mục tiêu đó.

