# Short-circuit evaluation trong biểu thức AND, OR

Trong **VALIDATION_TESTING_TEST_DESIGN**, biểu thức điều kiện thường kết hợp nhiều phép kiểm tra để quyết định một hành động có được thực hiện hay không. Một số ngôn ngữ đánh giá các toán hạng theo cơ chế short-circuit: khi kết quả của toàn biểu thức đã được xác định, phần còn lại không được đánh giá. Cơ chế này giúp tránh thao tác không cần thiết và có thể bảo vệ chương trình khỏi truy cập dữ liệu không hợp lệ. Nhưng nếu test chỉ kiểm tra kết quả cuối mà không chú ý toán hạng bị bỏ qua, nhóm có thể bỏ sót lỗi về thứ tự gọi, tác dụng phụ, exception hoặc điều kiện bảo vệ.

Bài học này tập trung vào short-circuit trong AND và OR, cách dự đoán toán hạng nào được đánh giá, cách viết test để xác minh cả nhánh được chạy lẫn nhánh bị bỏ qua, và mối liên hệ với statement, branch, condition coverage và MC/DC.

## 1. Short-circuit evaluation là gì?

Short-circuit evaluation (đánh giá ngắn mạch) là cơ chế dừng đánh giá biểu thức logic ngay khi kết quả của toàn biểu thức đã được xác định mà không cần tính các toán hạng còn lại.

Với biểu thức gồm hai điều kiện A và B:

- **A AND B:** nếu A là false, toàn biểu thức chắc chắn false; B không cần được đánh giá.
- **A OR B:** nếu A là true, toàn biểu thức chắc chắn true; B không cần được đánh giá.

Quy tắc này thường được dùng trong biểu thức điều kiện có thứ tự đánh giá từ trái sang phải. Tuy nhiên, chi tiết phải dựa trên ngôn ngữ và loại biểu thức cụ thể; không được mặc định mọi ngôn ngữ hoặc mọi hệ truy vấn đều bảo đảm cùng một thứ tự.

### AND với short-circuit

| A | B có được đánh giá? | Kết quả A AND B |
|---|---|---|
| false | Không | false |
| true | Có | B |

Khi A là false, kết quả đã là false bất kể B có giá trị nào. Vì vậy, toán hạng B bị bỏ qua.

### OR với short-circuit

| A | B có được đánh giá? | Kết quả A OR B |
|---|---|---|
| true | Không | true |
| false | Có | B |

Khi A là true, kết quả đã là true bất kể B có giá trị nào. Vì vậy, toán hạng B bị bỏ qua.

Short-circuit là hành vi thực thi, không chỉ là phép rút gọn đại số. Nếu B gọi hàm, đọc thuộc tính, truy cập dịch vụ hoặc có thể ném exception, việc B có được đánh giá hay không ảnh hưởng trực tiếp đến hành vi quan sát được.

## 2. Bảng chân trị và đường đánh giá

Với hai điều kiện boolean, bảng chân trị đầy đủ như sau:

| A | B | A AND B | B được đánh giá trong AND? | A OR B | B được đánh giá trong OR? |
|---|---|---|---|---|---|
| false | false | false | Không | false | Có |
| false | true | false | Không | true | Có |
| true | false | false | Có | true | Không |
| true | true | true | Có | true | Không |

Bảng này cho thấy:

- AND bỏ qua B ở cả hai trường hợp A false.
- OR bỏ qua B ở cả hai trường hợp A true.
- B chỉ được đánh giá khi A chưa đủ để xác định kết quả.

Một bộ test chỉ kiểm tra giá trị trả về có thể không chứng minh B thực sự bị bỏ qua. Ví dụ, nếu B trả true nhưng không có tác dụng phụ, test có thể cho kết quả giống nhau dù B đã chạy. Để xác minh short-circuit, cần quan sát việc gọi B hoặc tạo tình huống mà B sẽ gây ra kết quả khác nếu bị đánh giá.

## 3. Cách viết AND và OR trong các ngôn ngữ

Tên toán tử và kiểu kết quả có thể khác nhau theo ngôn ngữ:

| Ngôn ngữ | AND ngắn mạch | OR ngắn mạch | Lưu ý |
|---|---|---|---|
| JavaScript | **&&** | **||** | Trả về một toán hạng, không nhất thiết là boolean |
| Java | **&&** | **||** | Toán hạng phải là boolean; **&** và **|** có thể đánh giá cả hai phía |
| C/C++ | **&&** | **||** | Phân biệt với toán tử bitwise **&** và **|** |
| Python | **and** | **or** | Trả về một trong các toán hạng theo truthiness |
| C# | **&&** | **||** | Phân biệt với toán tử boolean không ngắn mạch **&** và **|** |

Trong JavaScript, **&&** trả về toán hạng đầu tiên có giá trị falsy hoặc toán hạng cuối nếu tất cả đều truthy. **||** trả về toán hạng đầu tiên truthy hoặc toán hạng cuối nếu không có toán hạng truthy. Do đó, kết quả không nhất thiết là true hoặc false.

~~~js
const name = user && user.profile && user.profile.displayName;
const label = input || "Mặc định";
~~~

Trong ví dụ đầu, name có thể là null, undefined hoặc giá trị displayName. Trong ví dụ sau, label có thể là chính input hoặc chuỗi mặc định. Nếu hợp đồng yêu cầu boolean, hãy chuyển đổi rõ ràng bằng Boolean(...) hoặc một phép so sánh boolean thích hợp.

### Không nhầm toán tử logic với toán tử bitwise

**&&** và **||** thường có short-circuit trong các ngôn ngữ nêu trên. **&** và **|** thường là phép AND/OR theo bit hoặc phép toán trên boolean có đánh giá cả hai toán hạng. Dùng nhầm toán tử có thể làm một lời gọi hàm ở vế phải vẫn chạy dù vế trái đã đủ xác định kết quả.

Test cần xem đúng cú pháp của ngôn ngữ và kiểu dữ liệu. Không suy ra short-circuit chỉ từ việc biểu thức có chữ AND hoặc OR trong tài liệu nghiệp vụ.

## 4. AND: bảo vệ thao tác bằng điều kiện đứng trước

Một ứng dụng thường dùng AND để kiểm tra điều kiện an toàn trước khi thực hiện thao tác có thể lỗi:

~~~js
function canReadProfile(user, permissionService) {
  return user != null &&
    user.isActive === true &&
    permissionService.canRead(user.id);
}
~~~

Trong JavaScript, phép so sánh user != null ở đây cố ý bắt cả null và undefined. Nếu user không tồn tại, hai toán hạng sau bị bỏ qua. Nếu user tồn tại nhưng không hoạt động, lời gọi permissionService cũng bị bỏ qua.

Các test quan trọng:

| Test | User | isActive | Permission service | Kết quả | Lời gọi service |
|---|---|---|---|---|---|
| T1 | null | — | — | false | Không gọi |
| T2 | undefined | — | — | false | Không gọi |
| T3 | Có | false | Có thể trả true | false | Không gọi |
| T4 | Có | true | Trả false | false | Gọi một lần |
| T5 | Có | true | Trả true | true | Gọi một lần |

T1 đến T3 xác minh các guard phía trước ngăn truy cập hoặc gọi dependency không cần thiết. T4 và T5 xác minh toán hạng cuối được đánh giá khi các điều kiện trước đều đạt.

Nếu chỉ kiểm tra kết quả false ở T1 và T3, test có thể không phát hiện permissionService đã bị gọi nhầm. Dùng spy/mock hoặc bộ đếm lời gọi để kiểm tra tác dụng phụ của vế phải.

## 5. OR: dùng điều kiện đầu để quyết định có cần fallback

OR thường dùng khi một điều kiện đã đủ để chấp nhận hoặc khi cần chọn giá trị dự phòng:

~~~js
function canUseCachedResult(cache, request) {
  return cache.hasFreshValue(request.key) ||
    request.allowRemoteLookup;
}
~~~

Nếu cache có dữ liệu mới, vế phải không cần đánh giá. Nếu cache không có dữ liệu mới, hệ thống mới kiểm tra quyền tra cứu từ xa.

Một ví dụ khác:

~~~js
const displayName = profile.nickname || profile.legalName;
~~~

Nếu nickname truthy, legalName không được đọc theo cơ chế short-circuit. Nếu nickname falsy, legalName được dùng. Cần nhớ trong JavaScript các giá trị 0, false và chuỗi rỗng đều falsy; **||** có thể thay chúng bằng fallback dù chúng là giá trị hợp lệ theo nghiệp vụ.

### Phân biệt OR và nullish coalescing

Nếu chỉ muốn dùng fallback khi giá trị là null hoặc undefined, JavaScript có toán tử **??**:

~~~js
const timeoutA = configuredTimeout || 3000;
const timeoutB = configuredTimeout ?? 3000;
~~~

Nếu configuredTimeout là 0, timeoutA nhận 3000 còn timeoutB giữ 0. Đây là khác biệt nghiệp vụ quan trọng khi 0 là một giá trị có ý nghĩa.

**??** cũng có short-circuit theo quy tắc nullish, nhưng không đồng nghĩa với OR. Test cần xác minh chính sách fallback cho null, undefined, 0, false và chuỗi rỗng khi các giá trị đó có thể xuất hiện.

## 6. Short-circuit và thứ tự đánh giá

Trong các ngôn ngữ có quy định short-circuit theo thứ tự trái sang phải, toán hạng bên trái được đánh giá trước. Điều này có hệ quả:

- Điều kiện an toàn hoặc rẻ có thể được đặt trước.
- Điều kiện sau chỉ chạy khi điều kiện trước cho phép.
- Exception ở vế phải không xảy ra nếu vế phải bị bỏ qua.
- Tác dụng phụ ở vế phải cũng không xảy ra nếu vế phải bị bỏ qua.
- Thay đổi thứ tự toán hạng có thể làm thay đổi hành vi thực thi dù biểu thức tương đương về logic thuần túy.

Ví dụ:

~~~js
if (items.length > 0 && items[0].isAvailable) {
  addToCart(items[0]);
}
~~~

Nếu items là mảng hợp lệ và rỗng, vế phải không chạy nên không truy cập phần tử đầu tiên. Tuy nhiên, nếu items có thể là null, điều kiện đầu tiên cần bảo vệ cả trường hợp đó:

~~~js
if (items != null && items.length > 0 && items[0].isAvailable) {
  addToCart(items[0]);
}
~~~

Đừng đảo thứ tự thành items[0].isAvailable && items.length > 0; thao tác truy cập có thể lỗi trước khi điều kiện độ dài được kiểm tra.

### Thứ tự không phải lúc nào cũng là bảo đảm của ngôn ngữ

Nhiều ngôn ngữ lập trình quy định rõ short-circuit và thứ tự đánh giá cho toán tử logic. Nhưng trong SQL, bộ tối ưu truy vấn có thể biến đổi hoặc sắp xếp lại cách đánh giá điều kiện; không nên dựa vào thứ tự viết trong mệnh đề WHERE để bảo vệ một phép toán có thể lỗi.

Nếu cần bảo vệ phép chuyển đổi hoặc phép chia trong SQL, hãy dùng biểu thức an toàn hoặc cấu trúc được hệ quản trị cơ sở dữ liệu bảo đảm cho mục tiêu đó. Kiểm tra tài liệu của runtime/engine cụ thể trước khi viết test dựa vào thứ tự đánh giá.

## 7. Tác dụng phụ ở toán hạng bị bỏ qua

Một biểu thức logic có thể gọi hàm, ghi log, tăng bộ đếm, gửi yêu cầu hoặc thay đổi trạng thái. Nếu vế đó bị short-circuit, các tác dụng phụ không xảy ra.

Ví dụ:

~~~js
let auditCalls = 0;

function recordAudit() {
  auditCalls += 1;
  return true;
}

const allowed = isAuthenticated && recordAudit();
~~~

Khi isAuthenticated là false, recordAudit không được gọi và auditCalls giữ nguyên. Khi isAuthenticated là true, recordAudit được gọi.

Trong code sản phẩm, việc đặt tác dụng phụ vào biểu thức điều kiện có thể làm hành vi khó đọc. Nếu hành động phải luôn xảy ra, hãy tách nó thành câu lệnh rõ ràng thay vì phụ thuộc vào toán hạng được đánh giá.

### Những điều cần kiểm tra

- Vế phải bị bỏ qua thì không gọi dependency.
- Không gửi request hoặc ghi dữ liệu khi điều kiện trái đã quyết định kết quả.
- Không tăng bộ đếm hoặc ghi audit ngoài chính sách.
- Khi vế phải được đánh giá, tác dụng phụ xảy ra đúng số lần.
- Retry hoặc gọi lại biểu thức không tạo tác dụng phụ trùng ngoài dự kiến.

## 8. Exception trong toán hạng bên phải

Short-circuit có thể ngăn một exception phát sinh nếu biểu thức không cần đánh giá vế phải:

~~~js
function isAllowed(user, policy) {
  return user != null && policy.check(user.id);
}
~~~

Nếu user là null hoặc undefined, policy.check không được gọi. Nếu user tồn tại, policy.check có thể trả kết quả hoặc ném exception.

Test cần tách:

| Trường hợp | Kết quả mong đợi |
|---|---|
| User thiếu | false; policy.check không được gọi |
| User tồn tại, policy trả true | true |
| User tồn tại, policy trả false | false |
| User tồn tại, policy ném lỗi | Exception được xử lý/lan truyền theo hợp đồng |

Không viết test chỉ để chứng minh không có exception khi user thiếu; cần xác minh policy thực sự không được gọi. Đồng thời, không nuốt exception của vế phải khi vế phải đã được đánh giá, trừ khi hợp đồng quy định rõ.

## 9. Toán hạng nhiều hơn hai điều kiện

Với chuỗi AND:

~~~js
const eligible =
  account != null &&
  account.isActive &&
  account.balance >= amount &&
  riskService.isApproved(account.id);
~~~

Các điều kiện được đánh giá từ trái sang phải trong JavaScript. Một điều kiện false làm mọi điều kiện phía sau bị bỏ qua.

Với chuỗi OR:

~~~js
const shouldBlock =
  isSuspended(user) ||
  hasExpiredCredential(user) ||
  riskService.isBlocked(user.id);
~~~

Điều kiện true đầu tiên làm các điều kiện phía sau bị bỏ qua.

### Xây dựng test cho chuỗi AND

Với A AND B AND C, một tập test cơ bản để đi qua từng điểm dừng và đường thành công:

| Test | A | B | C | Điều kiện được đánh giá |
|---|---|---|---|---|
| A1 | false | — | — | A |
| A2 | true | false | — | A, B |
| A3 | true | true | false | A, B, C |
| A4 | true | true | true | A, B, C |

Ký hiệu — nghĩa là điều kiện đó không được đánh giá. A1 kiểm tra B và C bị bỏ qua; A2 kiểm tra C bị bỏ qua; A3 và A4 đi qua toàn bộ chuỗi.

### Xây dựng test cho chuỗi OR

Với A OR B OR C:

| Test | A | B | C | Điều kiện được đánh giá |
|---|---|---|---|---|
| O1 | true | — | — | A |
| O2 | false | true | — | A, B |
| O3 | false | false | true | A, B, C |
| O4 | false | false | false | A, B, C |

O1 kiểm tra B và C bị bỏ qua; O2 kiểm tra C bị bỏ qua; O3 và O4 đi qua toàn bộ chuỗi.

Các bảng giả định điều kiện có thể được thiết lập độc lập và mỗi điều kiện có thể trả về true hoặc false theo yêu cầu. Nếu điều kiện phụ thuộc lẫn nhau, cần xác định dữ liệu phù hợp để tạo ra từng đường đi khả thi.

## 10. Short-circuit và statement/branch/condition coverage

Short-circuit làm cho một số điều kiện không được đánh giá trong một lần chạy. Vì vậy, cần hiểu chính xác coverage đang đo:

- **Statement coverage:** câu lệnh hoặc biểu thức được thực thi đến mức nào theo công cụ.
- **Branch/decision coverage:** kết quả true và false của quyết định đã được đi qua chưa.
- **Condition coverage:** từng điều kiện thành phần đã nhận cả true và false chưa.
- **Condition/decision coverage:** kết hợp bao phủ quyết định và điều kiện.
- **MC/DC:** mỗi điều kiện có thể độc lập làm thay đổi kết quả quyết định hay không.

Một quyết định A AND B có thể cho kết quả false trong trường hợp A false mà B chưa hề được đánh giá. Điều đó không chứng minh B đã nhận false. Để kiểm tra B, cần test với A true và B false.

### Bao phủ đánh giá ngắn mạch

Khi cần kiểm tra hành vi thực thi, có thể theo dõi riêng:

- Điều kiện nào được đánh giá.
- Điều kiện nào bị bỏ qua.
- Mỗi điều kiện được đánh giá với kết quả true và false.
- Quyết định cuối cùng nhận cả true và false.

Một số công cụ cung cấp metric hoặc mode riêng cho short-circuit/condition coverage; tên gọi và định nghĩa có thể khác nhau. Không tự đồng nhất một metric với MC/DC nếu công cụ không định nghĩa như vậy.

## 11. MC/DC với biểu thức AND và OR

MC/DC (Modified Condition/Decision Coverage) yêu cầu chứng minh mỗi điều kiện thành phần có thể độc lập làm thay đổi kết quả quyết định trong khi các điều kiện còn lại được kiểm soát phù hợp. Short-circuit ảnh hưởng đến cách xây dựng cặp test vì có điều kiện không được đánh giá ở một thành viên của cặp.

Với A AND B, các cặp minh họa:

| Mục tiêu | Test 1 | Test 2 | Điều kiện thay đổi | Kết quả quyết định |
|---|---|---|---|---|
| Ảnh hưởng của A | A=true, B=true | A=false, B=true | A | true → false |
| Ảnh hưởng của B | A=true, B=true | A=true, B=false | B | true → false |

Trong cặp kiểm tra A, B có cùng giá trị logic dự kiến nhưng không được đánh giá ở trường hợp A false do short-circuit. Việc chấp nhận cặp này phụ thuộc tiêu chí MC/DC và cách xử lý masking được tiêu chuẩn/công cụ áp dụng.

Với A OR B:

| Mục tiêu | Test 1 | Test 2 | Điều kiện thay đổi | Kết quả quyết định |
|---|---|---|---|---|
| Ảnh hưởng của A | A=false, B=false | A=true, B=false | A | false → true |
| Ảnh hưởng của B | A=false, B=false | A=false, B=true | B | false → true |

Không chỉ đếm số lần một điều kiện true và false. Hãy lập cặp test chứng minh điều kiện đó có ảnh hưởng độc lập đến quyết định, và xác nhận cách công cụ/tiêu chuẩn xử lý điều kiện bị masking bởi short-circuit.

## 12. Đặt thứ tự điều kiện: an toàn, chi phí và ý nghĩa

Vì thứ tự đánh giá có thể quyết định toán hạng nào được chạy, thứ tự điều kiện cần được thiết kế có chủ đích.

Các nguyên tắc thường hữu ích:

- Đặt kiểm tra null/đối tượng tồn tại trước khi truy cập thuộc tính.
- Đặt điều kiện rẻ và có thể loại sớm trước điều kiện tốn chi phí, nếu điều đó không đổi hợp đồng.
- Đặt kiểm tra quyền hoặc điều kiện an toàn trước hành động phụ thuộc vào quyền.
- Tránh gọi dịch vụ ngoài hoặc thực hiện tác dụng phụ trong biểu thức nếu có thể tách ra rõ ràng.
- Không đổi thứ tự chỉ để tối ưu hiệu năng khi các toán hạng có tác dụng phụ hoặc có thể ném exception.

Ví dụ:

~~~js
const canProceed =
  request != null &&
  request.userId != null &&
  authorizationService.canAccess(request.userId) &&
  resourceService.isAvailable(request.resourceId);
~~~

Thứ tự này ngăn gọi authorization khi request hoặc userId thiếu. Nó cũng chỉ gọi resourceService khi quyền đã đạt. Nếu nghiệp vụ yêu cầu kiểm tra tài nguyên trước quyền, hoặc phải che giấu sự tồn tại của tài nguyên, thứ tự cần theo chính sách bảo mật đã được xác nhận.

### Tối ưu hóa không được thay đổi ý nghĩa

Điều kiện có chi phí cao có thể được đặt sau một guard rẻ, nhưng chỉ khi hai điều kiện có thể hoán đổi về mặt nghiệp vụ và tác dụng phụ. Nếu một điều kiện ghi audit hoặc truy cập hệ thống bên ngoài, đổi thứ tự có thể thay đổi bằng chứng, lỗi và thời gian quan sát.

Đo hiệu năng thực tế trước khi tối ưu. Short-circuit không phải lý do để giấu nhiều hành động nghiệp vụ trong một biểu thức phức tạp.

## 13. Kiểm thử giá trị falsy/truthy và dữ liệu thiếu

Trong JavaScript và Python, **&&/||** hoặc **and/or** hoạt động dựa trên truthiness, không chỉ boolean. Điều này tạo các trường hợp dễ bị bỏ sót:

| Giá trị | JavaScript truthiness | Có thể là dữ liệu hợp lệ? |
|---|---|---|
| false | Falsy | Có |
| 0 | Falsy | Có |
| -0 | Falsy | Có |
| NaN | Falsy | Tùy miền dữ liệu |
| Chuỗi rỗng | Falsy | Có thể có |
| null | Falsy | Có thể biểu thị thiếu |
| undefined | Falsy | Thường là chưa cung cấp |
| Mảng rỗng | Truthy | Có |
| Object rỗng | Truthy | Có |

Nếu yêu cầu chỉ fallback khi thiếu giá trị, **value || fallback** có thể sai khi 0, false hoặc chuỗi rỗng là giá trị hợp lệ. Hãy cân nhắc kiểm tra null/undefined rõ ràng hoặc dùng **??** trong JavaScript.

Trong Java, **&&** và **||** yêu cầu boolean nên không áp dụng bảng truthiness như JavaScript. Trong Python, danh sách rỗng, dict rỗng và số 0 là falsy. Test phải dùng quy tắc của ngôn ngữ thực tế, không mang giả định từ ngôn ngữ khác sang.

## 14. Những lỗi thường gặp khi thiết kế test short-circuit

1. **Chỉ kiểm tra kết quả cuối.** Không xác minh vế phải có bị bỏ qua hay không.
2. **Dùng mock trả giá trị vô hại.** Nếu vế phải bị gọi nhầm, test vẫn có thể PASS.
3. **Không kiểm tra exception ở vế phải.** Bỏ sót việc lỗi bị kích hoạt khi điều kiện trái đã đủ quyết định kết quả.
4. **Đảo thứ tự guard.** Có thể gây null dereference, truy cập dữ liệu trái phép hoặc gọi dependency thừa.
5. **Nhầm && với &.** Vế phải có thể luôn được đánh giá khi dùng toán tử không short-circuit.
6. **Dùng || để xử lý giá trị mặc định không đúng.** Các giá trị 0, false và chuỗi rỗng có thể bị thay thế.
7. **Giả định mọi ngôn ngữ có cùng thứ tự.** SQL và một số biểu thức khai báo có thể được tối ưu theo cách khác.
8. **Gộp quá nhiều điều kiện.** Khó biết điều kiện nào bị bỏ qua và test nào chứng minh được từng nhánh.
9. **Nhầm condition coverage với MC/DC.** Mỗi điều kiện nhận true/false chưa chứng minh ảnh hưởng độc lập.
10. **Không xét tác dụng phụ.** Audit, request, cập nhật dữ liệu hoặc bộ đếm có thể bị gọi sai số lần.
11. **Không kiểm tra đường thành công đầy đủ.** Các test chỉ tập trung vào guard false mà bỏ qua trường hợp mọi điều kiện đều đạt.
12. **Dựa vào thứ tự đánh giá trong môi trường không bảo đảm.** Có thể tạo test không ổn định hoặc phụ thuộc implementation detail.

## 15. Bộ test mẫu cho AND và OR

Với mỗi biểu thức, cần xác định:

- Giá trị của từng điều kiện.
- Điều kiện nào thực sự được đánh giá.
- Kết quả toàn biểu thức.
- Dependency hoặc tác dụng phụ nào được gọi.
- Exception nào có thể phát sinh nếu toán hạng được đánh giá.

### Ví dụ test cho AND

~~~text
ID: TC-SC-AND-001
Biểu thức: isUserPresent(user) AND hasPermission(user)

Test A:
  user = null
  Expected:
    - Kết quả false.
    - hasPermission không được gọi.

Test B:
  user tồn tại
  isUserPresent = true
  hasPermission = false
  Expected:
    - Kết quả false.
    - hasPermission được gọi đúng một lần.

Test C:
  user tồn tại
  isUserPresent = true
  hasPermission = true
  Expected:
    - Kết quả true.
    - hasPermission được gọi đúng một lần.
~~~

### Ví dụ test cho OR

~~~text
ID: TC-SC-OR-001
Biểu thức: hasValidCache(key) OR fetchFromRemote(key)

Test A:
  Cache hợp lệ
  Expected:
    - Kết quả true.
    - fetchFromRemote không được gọi.

Test B:
  Cache không hợp lệ
  Remote trả true
  Expected:
    - Kết quả true.
    - fetchFromRemote được gọi đúng một lần.

Test C:
  Cache không hợp lệ
  Remote trả false
  Expected:
    - Kết quả false.
    - fetchFromRemote được gọi đúng một lần.
~~~

### Ví dụ test khi vế phải ném exception

~~~text
ID: TC-SC-ERR-001
Biểu thức: user khác null AND policy.check(user.id)

Test A:
  user = null
  policy.check được cấu hình để ném exception nếu bị gọi
  Expected:
    - Kết quả false.
    - Không có exception.
    - policy.check không được gọi.

Test B:
  user tồn tại
  policy.check ném PolicyUnavailableError
  Expected:
    - Exception được xử lý hoặc lan truyền theo hợp đồng.
    - Không bị biến thành kết quả cho phép.
~~~

Các ví dụ dùng tên hàm minh họa. Trong test thực tế, dùng spy/mock hoặc dependency injection để quan sát số lần gọi, đồng thời xác minh kết quả và tác dụng phụ.

## 16. Checklist trước khi chốt test short-circuit

- [ ] Đã xác định ngôn ngữ/runtime và toán tử có short-circuit.
- [ ] Đã xác định thứ tự đánh giá được bảo đảm trong môi trường đó.
- [ ] Mỗi biểu thức AND có test cho đường A false, đường B false và đường cả hai true.
- [ ] Mỗi biểu thức OR có test cho đường A true, đường B true và đường cả hai false.
- [ ] Đã kiểm tra toán hạng bị bỏ qua không được gọi.
- [ ] Đã kiểm tra toán hạng được đánh giá có kết quả true và false.
- [ ] Exception ở vế phải được kiểm tra khi vế phải thực sự được đánh giá.
- [ ] Tác dụng phụ và số lần gọi dependency được xác minh.
- [ ] Các guard bảo vệ null, trạng thái và quyền được đặt đúng thứ tự.
- [ ] Đã kiểm tra falsy/truthy và giá trị mặc định theo ngôn ngữ.
- [ ] Không nhầm toán tử logic với bitwise hoặc toán tử không short-circuit.
- [ ] Condition coverage và MC/DC được phân biệt rõ.
- [ ] Không dựa vào thứ tự đánh giá mà SQL/runtime không bảo đảm.
- [ ] Mỗi nhánh có expected result và bằng chứng quan sát được.

## 17. Bài tập áp dụng

Một chức năng cho phép người dùng tải tài liệu khi thỏa biểu thức:

~~~js
user != null &&
user.isActive &&
document != null &&
document.isReadable &&
permissionService.canDownload(user.id, document.id)
~~~

Hãy thực hiện:

1. Liệt kê thứ tự đánh giá và điều kiện nào bị bỏ qua khi từng điều kiện trước trả false.
2. Tạo test cho user null, user không hoạt động, document null, document không đọc được và quyền tải bị từ chối.
3. Tạo test cho trường hợp tất cả điều kiện đạt.
4. Dùng spy để xác minh permissionService chỉ được gọi khi bốn điều kiện trước đều đạt.
5. Cấu hình permissionService ném lỗi và kiểm tra lỗi chỉ xuất hiện khi lời gọi được thực hiện.
6. Đánh giá liệu thứ tự kiểm tra quyền và khả năng đọc tài liệu có phù hợp chính sách bảo mật hay không.
7. Đối chiếu bộ test với branch coverage, condition coverage và MC/DC nếu phạm vi yêu cầu.
8. Viết thêm một ví dụ OR dùng cache và remote fallback; kiểm tra remote bị bỏ qua khi cache hợp lệ.

**Tiêu chí tự đánh giá:** Dự đoán đúng điều kiện được đánh giá; chứng minh được toán hạng bị bỏ qua; kiểm tra kết quả và tác dụng phụ; xử lý exception đúng; không dựa vào giả định ngôn ngữ sai; có test cho cả đường từ chối và đường thành công.

Short-circuit evaluation làm cho kết quả logic và luồng thực thi gắn chặt với thứ tự toán hạng. Khi test cả kết quả, điều kiện được đánh giá, điều kiện bị bỏ qua và tác dụng phụ, nhóm có thể xác minh guard hoạt động an toàn, tránh gọi dependency thừa và đánh giá coverage đúng với hành vi thực tế.
