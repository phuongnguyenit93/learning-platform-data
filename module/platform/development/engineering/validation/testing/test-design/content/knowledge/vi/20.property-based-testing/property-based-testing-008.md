# Tránh thuộc tính đúng hiển nhiên hoặc sao chép thuật toán sản phẩm

Kiểm thử dựa trên thuộc tính (property-based testing - PBT) tạo nhiều đầu vào từ một miền dữ liệu rồi kiểm tra các quy tắc phải đúng với mọi đầu vào hợp lệ trong miền đó. Thay vì chỉ viết vài ví dụ cố định, người kiểm thử mô tả điều gì luôn phải đúng, để công cụ sinh dữ liệu và tìm phản ví dụ.

Giá trị của PBT phụ thuộc vào chất lượng thuộc tính. Một thuộc tính quá yếu có thể đúng với cả chương trình sai. Một thuộc tính sao chép thuật toán của sản phẩm có thể lặp lại cùng lỗi hoặc cùng giả định. Khi đó, công cụ có thể chạy hàng nghìn trường hợp mà vẫn không phát hiện được vấn đề.

Một thuộc tính tốt phải có khả năng phân biệt hành vi đúng với ít nhất một số hành vi sai có ý nghĩa. Nó cần xuất phát từ hợp đồng, bất biến hoặc quan hệ toán học/nghiệp vụ độc lập với cách cài đặt. Bài học này tập trung vào cách nhận diện thuộc tính hiển nhiên, tránh oracle vòng tròn, xây dựng quan hệ kiểm chứng độc lập và chứng minh rằng thuộc tính thực sự có sức phát hiện lỗi.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt thuộc tính có ý nghĩa với assertion quá yếu hoặc đúng hiển nhiên.
- Nhận diện oracle vòng tròn và thuộc tính sao chép thuật toán sản phẩm.
- Viết thuộc tính từ hợp đồng, bất biến và quy tắc nghiệp vụ độc lập.
- Kết hợp nhiều thuộc tính bổ sung để kiểm tra các khía cạnh khác nhau.
- Sử dụng quan hệ biến đổi (metamorphic relation) khi không có kết quả chuẩn cho từng đầu vào.
- Chọn generator để tạo dữ liệu đa dạng, hợp lệ và có chủ đích.
- Dùng shrinking để thu nhỏ phản ví dụ mà vẫn giữ nguyên nguyên nhân lỗi.
- Kiểm tra sức mạnh của thuộc tính bằng mutation testing và các triển khai sai có chủ đích.
- Phân biệt kiểm tra tính nhất quán với kiểm tra tính đúng đắn.
- Rà soát và duy trì bộ thuộc tính khi hợp đồng hoặc miền dữ liệu thay đổi.

## 1. Thuộc tính là oracle, không chỉ là câu khẳng định

Trong kiểm thử ví dụ (example-based testing), người viết chọn một đầu vào cụ thể và xác định đầu ra mong đợi. Trong PBT, người viết mô tả một quy tắc phải đúng với nhiều đầu vào được sinh tự động.

Ví dụ, với hàm sắp xếp danh sách số nguyên, thay vì chỉ kiểm tra một danh sách cố định, có thể phát biểu:

- Kết quả có thứ tự không giảm.
- Kết quả chứa đúng các phần tử đầu vào, kể cả số lần xuất hiện của từng phần tử.

Hai quy tắc này mô tả hợp đồng của phép sắp xếp mà không cần sao chép thuật toán sắp xếp trong test.

Một thuộc tính thường gồm:

1. **Miền đầu vào:** các giá trị mà quy tắc áp dụng.
2. **Điều kiện tiền đề:** giới hạn hoặc ràng buộc của dữ liệu.
3. **Biểu thức thuộc tính:** điều phải đúng với mọi đầu vào trong miền.
4. **Bằng chứng thất bại:** phản ví dụ cho thấy biểu thức không còn đúng.

Ví dụ:

~~~text
Với mọi danh sách số nguyên xs:
    ys = sort(xs)
    ys phải không giảm
    ys phải chứa đúng đa tập phần tử của xs
~~~

Điều quan trọng là hai khẳng định cuối được suy ra từ đặc tả của phép sắp xếp, không phải từ nội dung của hàm sort đang được kiểm thử.

### 1.1. Thuộc tính cần phân biệt đúng và sai

Một thuộc tính hữu ích phải có khả năng thất bại khi sản phẩm vi phạm quy tắc. Nếu thuộc tính đúng với mọi đầu ra, kể cả đầu ra sai, nó không cung cấp bằng chứng về hành vi cần kiểm tra.

Hãy hỏi:

- Nếu triển khai có lỗi phổ biến, thuộc tính này có thể thất bại không?
- Có một đầu ra sai nào vẫn thỏa thuộc tính không?
- Thuộc tính đang kiểm tra yêu cầu hay chỉ kiểm tra kiểu dữ liệu/hình dạng?
- Điều kiện tiền đề có quá rộng hoặc quá hẹp không?
- Oracle có độc lập với mã sản phẩm không?

Không phải mọi thuộc tính đơn giản đều vô ích. Kiểm tra kết quả không null hoặc kích thước không âm có thể là một phần của hợp đồng. Vấn đề xuất hiện khi chỉ dùng những khẳng định này để kết luận chức năng đúng.

## 2. Nhận diện thuộc tính đúng hiển nhiên hoặc quá yếu

Một thuộc tính đúng hiển nhiên (tautological hoặc vacuous property) là khẳng định luôn đúng do cách viết, điều kiện tiền đề hoặc quan hệ được chọn, kể cả khi hành vi mục tiêu bị lỗi. Một thuộc tính quá yếu không nhất thiết luôn đúng, nhưng cho phép quá nhiều kết quả sai đi qua.

### 2.1. Các dạng thường gặp

| Dạng thuộc tính | Ví dụ | Vì sao yếu |
|---|---|---|
| So sánh một biểu thức với chính nó | result equals result | Không ràng buộc hành vi |
| Kiểm tra chỉ hình dạng | Kết quả là một mảng | Mảng rỗng hoặc dữ liệu sai vẫn đạt |
| Kiểm tra một giới hạn quá rộng | Số lượng kết quả không âm | Nhiều kết quả sai vẫn không âm |
| Kiểm tra điều luôn đúng theo kiểu dữ liệu | Giá trị là chuỗi sau khi ép kiểu | Không xác minh nội dung hay quy tắc |
| Điều kiện tiền đề loại hết trường hợp khó | Chỉ kiểm tra khi đầu vào luôn hợp lệ hoàn hảo | Các lỗi ở dữ liệu biên và không hợp lệ không bao giờ được thử |
| Tự xác nhận bằng cùng kết quả | expected được tính từ actual | Oracle lặp lại kết quả cần kiểm tra |
| Kiểm tra một phần rất nhỏ của hợp đồng | Danh sách sau sort vẫn có cùng độ dài | Thứ tự và phần tử có thể sai |

### 2.2. Ví dụ: thuộc tính quá yếu cho hàm sắp xếp

Giả sử hàm sort nhận một danh sách và trả về danh sách đã sắp xếp.

Các thuộc tính sau có vẻ hợp lý nhưng chưa đủ:

- Kết quả là một danh sách.
- Độ dài kết quả bằng độ dài đầu vào.
- Gọi sort hai lần cho kết quả giống gọi một lần.

Triển khai sai chỉ trả lại danh sách đầu vào vẫn thỏa cả ba khẳng định. Một triển khai khác có thể bỏ một phần tử rồi nhân đôi phần tử khác để giữ nguyên độ dài.

Thuộc tính idempotence — sort(sort(xs)) bằng sort(xs) — có thể hữu ích như một quan hệ bổ sung, nhưng không chứng minh kết quả đã được sắp xếp. Nó cần đi cùng bất biến về thứ tự và bảo toàn phần tử.

### 2.3. Kiểm tra bằng phản ví dụ giả định

Trước khi chấp nhận một thuộc tính, hãy thử nghĩ ra một triển khai sai đơn giản:

- Hàm luôn trả về danh sách rỗng.
- Hàm trả lại nguyên đầu vào.
- Hàm loại bỏ phần tử trùng.
- Hàm đảo ngược danh sách.
- Hàm chỉ xử lý phần tử đầu tiên.

Nếu triển khai sai vẫn vượt qua toàn bộ thuộc tính, bộ thuộc tính cần được tăng cường. Đây là cách rà soát nhanh trước khi chạy công cụ PBT.

## 3. Oracle vòng tròn và sao chép thuật toán sản phẩm

Oracle là cơ sở độc lập để xác định kết quả nào được chấp nhận. Trong PBT, oracle thường là một biểu thức hoặc hàm kiểm tra thuộc tính. Nếu oracle dùng cùng thuật toán, cùng helper hoặc cùng giả định với sản phẩm, hai bên có thể cùng sai theo một cách.

### 3.1. Sao chép thuật toán

Ví dụ không tốt:

~~~javascript
function expectedSort(values) {
  return values.sort((a, b) => a - b);
}

property(values, () => {
  assertEqual(sortUnderTest(values), expectedSort(values));
});
~~~

Nếu sortUnderTest và expectedSort cùng dùng cùng thư viện, cùng comparator hoặc cùng cách xử lý giá trị đặc biệt, lỗi chung có thể khiến test vẫn PASS. Test đang so sánh hai lần chạy của cùng một cách cài đặt thay vì kiểm tra hợp đồng độc lập.

Sao chép thuật toán còn tạo thêm rủi ro bảo trì: khi sản phẩm và test được sửa cùng lúc theo một hiểu lầm, test có thể tiếp tục chấp nhận hành vi sai.

### 3.2. Oracle vòng tròn

Một oracle vòng tròn dùng chính kết quả cần kiểm tra để tạo ra kỳ vọng:

~~~javascript
const actual = calculate(input);
const expected = normalize(actual);
assertEqual(actual, expected);
~~~

Khẳng định này chỉ có ý nghĩa nếu normalize độc lập kiểm tra một quy tắc có căn cứ. Nếu normalize chỉ làm cho actual tự khớp với chính nó, test không xác minh tính đúng đắn.

Các dấu hiệu cảnh báo:

- Hàm expected gọi lại hàm sản phẩm hoặc cùng module triển khai.
- Test và sản phẩm dùng chung một comparator, parser hoặc công thức phức tạp.
- Kỳ vọng được tạo từ actual mà không có bất biến độc lập.
- Test chỉ so sánh hai đầu ra từ cùng một thư viện.
- Khi sửa thuật toán sản phẩm, test cũng phải sao chép đúng thay đổi thuật toán đó dù hợp đồng không đổi.

### 3.3. Khi dùng chung code vẫn có thể hợp lý

Không phải mọi chia sẻ code giữa test và sản phẩm đều sai. Có thể dùng chung kiểu dữ liệu, fixture, parser dữ liệu kiểm thử hoặc tiện ích không chứa logic đang được kiểm chứng. Tuy nhiên, phần quyết định oracle phải độc lập đủ để phát hiện lỗi trong hành vi mục tiêu.

Nếu không thể tránh dùng chung một thành phần, cần bổ sung bằng chứng khác như ví dụ chuẩn đã được xác nhận, bất biến miền, kiểm thử tích hợp hoặc triển khai tham chiếu độc lập.

## 4. Xây dựng thuộc tính từ hợp đồng và bất biến độc lập

Thay vì hỏi “thuật toán hiện tại làm gì?”, hãy hỏi “theo yêu cầu, điều gì phải luôn đúng?”. Nguồn để tạo thuộc tính có thể gồm:

- Đặc tả chức năng và tiêu chí chấp nhận.
- Quy tắc nghiệp vụ và bảng quyết định.
- Bất biến dữ liệu.
- Hợp đồng API hoặc giao thức.
- Quy luật toán học đã được xác nhận.
- Quan hệ giữa trạng thái trước và sau thao tác.
- Giới hạn an toàn, bảo mật và phân quyền.

### 4.1. Thuộc tính từ bất biến

Bất biến là điều kiện phải được giữ đúng trong mọi trạng thái hợp lệ hoặc sau mọi thao tác thuộc phạm vi.

Ví dụ:

- Tổng số chỗ đã xác nhận không vượt sức chứa.
- Số dư tài khoản không âm nếu nghiệp vụ cấm số dư âm.
- Một mã yêu cầu idempotency không tạo hai giao dịch thu tiền thành công.
- Mỗi bài nộp thuộc đúng người học và bài tập.
- Một bản ghi đã xóa mềm không xuất hiện trong danh sách hoạt động theo hợp đồng.

Các thuộc tính này mô tả kết quả nghiệp vụ mà không cần biết sản phẩm dùng vòng lặp, truy vấn hay cấu trúc dữ liệu nào.

### 4.2. Thuộc tính cần xác định rõ miền áp dụng

Không nên áp dụng một bất biến ngoài phạm vi mà nó đúng.

Ví dụ, “số dư không bao giờ âm” có thể sai với tài khoản thấu chi được phép. Khi đó, miền áp dụng phải ghi rõ loại tài khoản, hạn mức và chính sách.

Một thuộc tính tốt nêu:

- Loại đối tượng.
- Trạng thái áp dụng.
- Điều kiện tiền đề.
- Đơn vị và độ chính xác.
- Ngoại lệ được quy định.

Nếu miền áp dụng mơ hồ, generator có thể tạo dữ liệu hợp lệ theo kiểu nhưng không hợp lệ theo nghiệp vụ, làm test báo lỗi sai hoặc vô tình loại bỏ tình huống cần kiểm tra.

## 5. Ví dụ đầy đủ: kiểm tra hàm sắp xếp mà không sao chép thuật toán

Giả sử hợp đồng yêu cầu sort danh sách số nguyên theo thứ tự tăng dần, giữ lại mọi phần tử và số lần xuất hiện của chúng.

### 5.1. Thuộc tính yếu

~~~text
Với mọi xs:
    ys = sort(xs)
    length(ys) == length(xs)
    sort(ys) == ys
~~~

Hai khẳng định này chưa đủ. Hàm trả lại đầu vào có thể vượt qua. Hàm loại bỏ một giá trị rồi thêm một giá trị trùng khác cũng có thể giữ nguyên độ dài.

### 5.2. Thuộc tính độc lập

~~~text
Với mọi danh sách số nguyên xs:
    ys = sort(xs)

    Property 1:
        ys không giảm

    Property 2:
        mỗi số nguyên xuất hiện trong ys
        với đúng số lần xuất hiện trong xs
~~~

Property 1 kiểm tra thứ tự bằng cách so sánh từng cặp phần tử kề nhau. Property 2 kiểm tra đa tập phần tử bằng bảng tần suất. Cả hai phép kiểm tra đều không gọi lại thuật toán sort của sản phẩm.

### 5.3. Mã giả cho oracle

~~~javascript
function isNonDecreasing(values) {
  for (let i = 1; i < values.length; i++) {
    if (values[i - 1] > values[i]) return false;
  }
  return true;
}

function sameMultiset(left, right) {
  if (left.length !== right.length) return false;

  const counts = new Map();
  for (const value of left) {
    counts.set(value, (counts.get(value) ?? 0) + 1);
  }

  for (const value of right) {
    const count = counts.get(value) ?? 0;
    if (count === 0) return false;
    if (count === 1) counts.delete(value);
    else counts.set(value, count - 1);
  }

  return counts.size === 0;
}

property(integerLists, (input) => {
  const output = sortUnderTest(input);
  assert(isNonDecreasing(output));
  assert(sameMultiset(input, output));
});
~~~

Oracle này kiểm tra hai bất biến của kết quả. Nó không tính trước danh sách đã sắp xếp bằng một thuật toán khác. Với danh sách số nguyên, phép so sánh và bảng tần suất là cách kiểm chứng trực tiếp hợp đồng.

### 5.4. Các lỗi mà từng thuộc tính phát hiện

| Triển khai sai giả định | Thuộc tính có thể phát hiện |
|---|---|
| Trả lại đầu vào chưa sắp xếp | Không giảm |
| Đảo thứ tự thành giảm dần | Không giảm |
| Bỏ phần tử trùng | Bảo toàn đa tập |
| Thêm phần tử giả | Bảo toàn đa tập |
| Thay một giá trị bằng giá trị khác | Bảo toàn đa tập |
| Sắp xếp đúng nhưng thay đổi số lần xuất hiện | Bảo toàn đa tập |

Hai thuộc tính bổ sung cho nhau. Chỉ kiểm tra thứ tự có thể bỏ sót mất phần tử; chỉ kiểm tra đa tập có thể bỏ sót thứ tự sai.

### 5.5. Khi hợp đồng có thêm yêu cầu ổn định

Nếu hợp đồng yêu cầu stable sort, các phần tử có cùng khóa phải giữ thứ tự tương đối ban đầu. Cần tạo đầu vào gồm phần tử có khóa bằng nhau nhưng mang định danh hoặc chỉ số nguồn khác nhau.

Oracle có thể kiểm tra rằng với mọi cặp phần tử đầu vào có cùng khóa, nếu phần tử thứ nhất đứng trước phần tử thứ hai trong đầu vào thì chúng vẫn theo thứ tự đó trong kết quả. Không nên dùng một stable sort khác làm oracle nếu triển khai tham chiếu có thể chia sẻ cùng lỗi.

Nếu hợp đồng không yêu cầu ổn định, không thêm assertion về thứ tự tương đối của phần tử cùng khóa. Thuộc tính phải phản ánh hợp đồng thực tế.

## 6. Dùng metamorphic testing khi không có đầu ra chuẩn

Trong một số bài toán, rất khó tính kết quả đúng cho từng đầu vào. **Metamorphic testing** kiểm tra quan hệ giữa nhiều lần chạy khi đầu vào được biến đổi theo một quy tắc. Quan hệ này được gọi là metamorphic relation.

Ví dụ, thay vì biết chính xác kết quả của một phép xử lý phức tạp, ta có thể biết rằng một phép biến đổi đầu vào phải làm đầu ra thay đổi theo cách nhất định.

### 6.1. Quan hệ biến đổi cho phép sắp xếp

Một số quan hệ có thể dùng:

- Hoán vị thứ tự đầu vào không làm thay đổi dãy giá trị đã sắp xếp nếu chỉ quan tâm giá trị.
- Thêm một phần tử x vào đầu vào thì đầu ra mới phải chứa thêm đúng một lần x và vẫn không giảm.
- Sắp xếp kết quả lần nữa không thay đổi kết quả.

Các quan hệ này hữu ích nhưng không thay thế hai bất biến độc lập ở phần trước. Ví dụ, hàm luôn trả về danh sách rỗng có thể thỏa quan hệ hoán vị và idempotence. Do đó, metamorphic relation cũng cần được đánh giá sức phân biệt.

### 6.2. Quan hệ biến đổi cho phép tính giảm giá

Giả sử một hàm tính số tiền phải trả từ giá gốc và tỷ lệ giảm giá. Hợp đồng quy định tỷ lệ nằm trong miền hợp lệ, tiền phải trả không âm và không vượt giá gốc; tỷ lệ giảm lớn hơn không được làm số tiền phải trả tăng lên, theo chính sách làm tròn đã xác nhận.

Các thuộc tính độc lập có thể gồm:

- Tỷ lệ giảm bằng 0 thì số tiền phải trả bằng giá gốc.
- Tỷ lệ giảm ở mức tối đa được cho phép thì kết quả theo chính sách tương ứng.
- Số tiền phải trả nằm trong miền hợp lệ.
- Với cùng giá gốc, tăng tỷ lệ giảm không làm số tiền phải trả tăng.

Không nên sao chép công thức nội bộ của hàm tính giá vào oracle nếu mục tiêu là kiểm tra công thức. Hãy suy ra các bất biến từ chính sách, và dùng ví dụ chuẩn đã được nghiệp vụ xác nhận để kiểm tra quy tắc làm tròn.

### 6.3. Cảnh báo với quan hệ biến đổi

Một quan hệ biến đổi có thể đúng nhưng vẫn quá yếu. Ví dụ, “đổi đầu vào thì đầu ra không đổi” có thể đúng với một số phép chuẩn hóa, nhưng nếu dùng sai miền hoặc sai phép biến đổi, nó có thể chấp nhận một hàm luôn trả hằng số.

Trước khi dùng quan hệ:

- Xác định điều kiện áp dụng.
- Xác định đầu vào gốc và đầu vào biến đổi.
- Nêu chính xác quan hệ giữa hai đầu ra.
- Tìm triển khai sai vẫn thỏa quan hệ.
- Kết hợp với thuộc tính trực tiếp hoặc ví dụ chuẩn khi có thể.

## 7. Tránh kiểm tra hai triển khai cùng chia sẻ một lỗi

Differential testing so sánh kết quả của nhiều triển khai hoặc phiên bản trên cùng dữ liệu. Cách này hữu ích khi có một triển khai tham chiếu độc lập, nhưng không tự động tạo ra oracle đúng.

### 7.1. Rủi ro của triển khai tham chiếu

Hai triển khai có thể cùng sai nếu:

- Cùng dùng một thư viện phụ thuộc.
- Cùng dựa trên một đặc tả bị hiểu sai.
- Một triển khai được sao chép từ triển khai kia.
- Cùng dùng một helper chứa lỗi.
- Cùng bỏ qua một trường hợp biên.

Nếu cả hai trả cùng kết quả sai, phép so sánh vẫn PASS.

### 7.2. Đánh giá tính độc lập

Trước khi tin triển khai tham chiếu, hãy xem:

- Ai viết và dựa trên nguồn nào?
- Thuật toán hoặc thư viện có độc lập không?
- Có dùng chung comparator, parser, schema hoặc hàm chuẩn hóa không?
- Có bộ ví dụ chuẩn được xác nhận độc lập không?
- Có bất biến miền để kiểm tra kết quả mà không phụ thuộc hai triển khai không?

Một mô hình tham chiếu nhỏ, đơn giản và dễ kiểm tra có thể hữu ích hơn việc sao chép toàn bộ thuật toán sản phẩm. Với miền nhỏ, có thể dùng vét cạn hoặc bảng chân trị làm chuẩn; với miền lớn, dùng bất biến và quan hệ biến đổi.

## 8. Generator phải tạo dữ liệu có sức thử

Ngay cả thuộc tính tốt cũng ít giá trị nếu generator chỉ tạo dữ liệu đơn giản hoặc không đi tới vùng có rủi ro.

### 8.1. Chọn miền đầu vào

Generator cần phản ánh:

- Giá trị thông thường.
- Giá trị biên và giới hạn.
- Dữ liệu rỗng hoặc tối thiểu.
- Dữ liệu lớn hoặc cấu trúc lồng nhau.
- Giá trị trùng lặp.
- Dữ liệu Unicode, dấu âm, số rất lớn hoặc độ chính xác cao khi có liên quan.
- Dữ liệu không hợp lệ nếu mục tiêu là kiểm tra từ chối.

Không trộn đầu vào hợp lệ và không hợp lệ trong cùng một property nếu kỳ vọng của chúng khác nhau mà không phân loại rõ. Có thể tạo generator riêng hoặc dùng điều kiện tiền đề được kiểm soát.

### 8.2. Tránh điều kiện tiền đề làm mất vùng khó

Ví dụ:

~~~text
assume(input.length > 0)
assume(all values are unique)
assume(all values are positive)
~~~

Các điều kiện này loại bỏ danh sách rỗng, phần tử trùng và số âm. Nếu các tình huống đó thuộc phạm vi hợp đồng, generator đã vô tình tạo điểm mù.

Điều kiện tiền đề chỉ nên loại những dữ liệu ngoài miền của thuộc tính. Nếu cần kiểm tra từ chối đầu vào không hợp lệ, hãy tạo property riêng cho hành vi từ chối.

### 8.3. Phân phối dữ liệu

Một generator có thể sinh giá trị đúng miền nhưng phân phối không phù hợp. Ví dụ, số nguyên ngẫu nhiên trong khoảng rất rộng có thể hiếm khi sinh 0, 1 hoặc các giá trị sát giới hạn.

Có thể tăng khả năng gặp tình huống quan trọng bằng cách:

- Tạo nhóm giá trị biên riêng.
- Dùng weighted choice cho lớp dữ liệu có rủi ro cao.
- Sinh cấu trúc có độ sâu hoặc kích thước được kiểm soát.
- Cố ý tạo dữ liệu trùng, rỗng hoặc đối xứng.
- Kết hợp generator ngẫu nhiên với ví dụ cố định đã được xác nhận.

Không dựa vào ngẫu nhiên để bảo đảm một trường hợp quan trọng sẽ xuất hiện. Những trường hợp bắt buộc cần test xác định hoặc chiến lược sinh có bảo đảm.

## 9. Shrinking và chất lượng phản ví dụ

Khi một thuộc tính thất bại, công cụ PBT thường cố thu nhỏ đầu vào để tìm phản ví dụ đơn giản hơn. Quá trình này gọi là shrinking.

Ví dụ, một danh sách 500 phần tử làm lộ lỗi sắp xếp. Shrinker có thể rút về danh sách hai hoặc ba phần tử vẫn tái hiện lỗi. Phản ví dụ nhỏ giúp hiểu nguyên nhân và tạo regression test dễ đọc.

### 9.1. Shrinker tốt

Một shrinker hữu ích nên:

- Giữ đầu vào trong miền hợp lệ của property.
- Giảm kích thước hoặc độ phức tạp một cách có ý nghĩa.
- Giữ được điều kiện làm lỗi tái hiện.
- Kết thúc trong giới hạn hợp lý.
- Tạo ra phản ví dụ dễ hiểu.

### 9.2. Shrinker không nên phá hỏng tiền đề

Nếu property áp dụng cho danh sách có ít nhất một phần tử, shrinker không nên biến phản ví dụ thành danh sách rỗng rồi báo lỗi không còn liên quan. Nếu thuộc tính áp dụng cho số tiền trong một loại tiền tệ, shrinker cần giữ đơn vị và độ chính xác hợp lệ.

Khi shrinker tạo dữ liệu ngoài miền, lỗi có thể biến mất hoặc chuyển thành lỗi khác. Cần xác minh phản ví dụ cuối cùng vẫn thỏa tiền đề.

### 9.3. Lưu phản ví dụ

Khi phát hiện lỗi, lưu:

- Seed hoặc cách tái tạo ngẫu nhiên.
- Đầu vào đã shrink.
- Phiên bản sản phẩm và cấu hình generator.
- Tên property thất bại.
- Kết quả thực tế và kết quả kỳ vọng.
- Môi trường và phụ thuộc liên quan.

Chuyển phản ví dụ thành regression test xác định nếu lỗi có giá trị bảo vệ lâu dài. Không chỉ lưu seed nếu phiên bản thư viện hoặc chiến lược sinh có thể thay đổi kết quả.

## 10. Kiểm chứng sức mạnh của thuộc tính bằng mutation testing

Một cách thực tế để đánh giá thuộc tính có đủ mạnh hay không là cố ý tạo các triển khai sai nhỏ rồi kiểm tra property có phát hiện được không. Cách này gần với mutation testing.

### 10.1. Mutation là gì?

Mutation là một thay đổi nhỏ có chủ đích nhằm mô phỏng lỗi lập trình, ví dụ:

- Đổi toán tử lớn hơn thành lớn hơn hoặc bằng.
- Bỏ một nhánh điều kiện.
- Trả lại đầu vào thay vì xử lý.
- Bỏ phần tử trùng.
- Đảo thứ tự so sánh.
- Không cập nhật trạng thái sau thao tác.

Nếu bộ thuộc tính vẫn PASS với một mutant có hành vi sai trong phạm vi, có thể property đang yếu hoặc generator không tạo được dữ liệu làm lộ lỗi.

### 10.2. Ví dụ với hàm sort

| Mutant | Hành vi sai | Property cần phát hiện |
|---|---|---|
| M1 | Trả lại đầu vào | Không giảm |
| M2 | Đảo danh sách | Không giảm |
| M3 | Loại bỏ phần tử trùng | Bảo toàn đa tập |
| M4 | Thay phần tử bằng 0 | Bảo toàn đa tập |
| M5 | Chỉ sắp xếp nửa đầu | Không giảm hoặc bất biến đa tập kết hợp |
| M6 | Sắp xếp giảm dần | Không giảm |

Một mutant có thể sống sót vì nó tương đương về mặt hành vi trong miền đang xét, hoặc vì generator không tạo đầu vào kích hoạt khác biệt. Cần phân tích trước khi kết luận property yếu.

### 10.3. Mutation score không phải mục tiêu duy nhất

Tỷ lệ mutant bị phát hiện có thể giúp đánh giá sức mạnh bộ test, nhưng không thay thế phân tích chất lượng:

- Mutant có thực sự đại diện cho lỗi có ý nghĩa không?
- Có mutant tương đương không thể phân biệt theo hợp đồng không?
- Generator có tạo đủ dữ liệu để kích hoạt mutant không?
- Property thất bại vì hành vi sai hay vì oracle sai?

Đừng tối ưu một con số mutation score bằng cách thêm assertion tùy tiện hoặc thay đổi mã sản phẩm chỉ để giết mutant. Mục tiêu là phát hiện lỗi thực tế với oracle có căn cứ.

## 11. Ví dụ nghiệp vụ: thuộc tính cho ghi danh khóa học

Giả sử một khóa học có sức chứa hữu hạn. Người học đủ điều kiện có thể ghi danh khi khóa học mở và còn chỗ. Một yêu cầu ghi danh có thể được gửi lại do timeout.

### 11.1. Thuộc tính yếu

Các khẳng định sau chưa đủ nếu đứng riêng:

- Hàm ghi danh không ném exception.
- Phản hồi có trường status.
- Số lượng ghi danh sau thao tác là một số.
- Gọi lại cùng hàm trả về một phản hồi hợp lệ.

Chúng không chứng minh đúng quyền, không vượt sức chứa hoặc không tạo ghi danh trùng.

### 11.2. Thuộc tính dựa trên bất biến

Với mọi trạng thái ban đầu hợp lệ và mọi chuỗi yêu cầu trong phạm vi:

- Số ghi danh đang hoạt động không vượt sức chứa.
- Người không đủ điều kiện không có ghi danh hoạt động.
- Cùng một khóa idempotency không tạo hai ghi danh cho cùng một người học và khóa học.
- Khi khóa học đóng, yêu cầu mới không tạo ghi danh theo chính sách đã xác nhận.
- Một ghi danh hoạt động phải thuộc một người học và một khóa học hợp lệ.

Các thuộc tính này cần generator tạo được nhiều người học, sức chứa, trạng thái khóa học, điều kiện tiên quyết và chuỗi retry.

### 11.3. Không sao chép logic sản phẩm

Không nên viết hàm expectedEnrollment bằng cách sao chép nguyên điều kiện if/else của service ghi danh rồi so sánh kết quả. Nếu điều kiện trong service bị sai, bản sao có thể sai giống hệt.

Thay vào đó:

- Dùng mô hình miền nhỏ, độc lập để tính sức chứa và điều kiện cho phép.
- Kiểm tra bất biến sau mỗi thao tác.
- Dùng bảng quyết định đã được nghiệp vụ xác nhận cho các điều kiện quan trọng.
- Dùng một tập ví dụ chuẩn cho các trường hợp có ưu tiên hoặc ngoại lệ.
- Kiểm tra tác dụng phụ trong kho dữ liệu hoặc event log bằng truy vấn độc lập.

### 11.4. Property theo chuỗi thao tác

PBT có thể sinh chuỗi thao tác như ghi danh, hủy, retry và đóng khóa học. Sau mỗi thao tác, kiểm tra bất biến:

~~~text
for each operation in generatedOperations:
    apply operation to system under test
    update independent reference model

    assert activeEnrollments(course) <= course.capacity
    assert no duplicate enrollment key exists
    assert every active enrollment belongs to an eligible learner
~~~

Reference model phải đơn giản và độc lập. Nếu nó sao chép nguyên thứ tự xử lý hoặc cùng truy vấn dữ liệu như sản phẩm, nó có thể không phát hiện sai khác.

## 12. Phân biệt thuộc tính, ví dụ chuẩn và test hồi quy

PBT không loại bỏ test ví dụ. Mỗi dạng có vai trò riêng:

| Dạng kiểm thử | Vai trò | Điểm cần chú ý |
|---|---|---|
| Property-based | Kiểm tra quy tắc trên nhiều đầu vào được sinh | Thuộc tính và generator phải đủ mạnh |
| Example-based | Bảo vệ một tình huống cụ thể đã biết | Chọn ví dụ có giá trị và oracle rõ |
| Golden test | So sánh với kết quả chuẩn đã được xác nhận | Dữ liệu chuẩn phải có nguồn và được quản lý |
| Metamorphic test | Kiểm tra quan hệ giữa các lần chạy | Quan hệ biến đổi có thể yếu nếu dùng đơn lẻ |
| Differential test | So sánh các triển khai độc lập | Kiểm tra mức độ độc lập và lỗi chung |
| Regression test | Bảo vệ lỗi đã phát hiện | Lưu phản ví dụ tối thiểu và điều kiện tái hiện |

Một bộ kiểm thử tốt thường kết hợp các dạng này. Property bao phủ rộng; ví dụ chuẩn bảo vệ các trường hợp nghiệp vụ đặc biệt; regression giữ lại phản ví dụ đã tìm được.

## 13. Quy trình thiết kế thuộc tính có sức phân biệt

Có thể dùng quy trình sau cho một chức năng:

1. **Đọc hợp đồng.** Xác định đầu vào, miền hợp lệ, kết quả, ngoại lệ và tác dụng phụ.
2. **Liệt kê bất biến.** Viết các điều phải đúng trước, trong và sau thao tác.
3. **Xác định miền property.** Ghi điều kiện tiền đề và các ngoại lệ được phép.
4. **Viết thuộc tính độc lập.** Tránh gọi lại thuật toán hoặc helper đang được kiểm thử.
5. **Tìm triển khai sai giả định.** Thử hàm trả hằng số, bỏ dữ liệu, đảo thứ tự, lặp tác dụng phụ hoặc bỏ nhánh.
6. **Đánh giá khả năng phân biệt.** Xem từng thuộc tính có phát hiện các lỗi đó không.
7. **Thiết kế generator.** Tạo dữ liệu thông thường, biên, trùng, rỗng và các trạng thái quan trọng.
8. **Thiết kế shrinker.** Giữ miền hợp lệ và thu nhỏ phản ví dụ.
9. **Bổ sung quan hệ biến đổi hoặc oracle tham chiếu.** Chỉ dùng khi có căn cứ và đủ độc lập.
10. **Chạy property và phân tích phản ví dụ.** Xác minh lỗi, tiền đề và oracle.
11. **Thử mutation.** Đưa một số lỗi đại diện vào triển khai thử để kiểm tra sức mạnh property.
12. **Lưu regression và truy vết.** Liên kết property với yêu cầu, bất biến và rủi ro.

## 14. Bảng rà soát thuộc tính trước khi chấp nhận

| Câu hỏi rà soát | Dấu hiệu tốt | Dấu hiệu cần sửa |
|---|---|---|
| Thuộc tính bắt nguồn từ đâu? | Hợp đồng, bất biến hoặc quy luật độc lập | Sao chép biểu thức trong code |
| Có đầu ra sai vẫn vượt qua không? | Các lỗi đại diện bị phát hiện | Trả hằng số hoặc trả input vẫn PASS |
| Oracle có độc lập không? | Không gọi lại thuật toán sản phẩm | Dùng chung logic phức tạp |
| Miền áp dụng có rõ không? | Tiền đề và ngoại lệ được mô tả | assume loại nhiều tình huống quan trọng |
| Generator có đa dạng không? | Có dữ liệu biên, trùng, rỗng và cấu trúc lớn | Chỉ sinh dữ liệu nhỏ, thuận lợi |
| Property có bổ sung cho nhau không? | Mỗi property kiểm tra một khía cạnh cần thiết | Nhiều property lặp lại cùng một khẳng định yếu |
| Có kiểm tra được sức mạnh không? | Mutant đại diện bị phát hiện | Không biết property có thể bắt lỗi nào |
| Phản ví dụ có tái tạo được không? | Seed, input và phiên bản được lưu | Chỉ lưu thông báo lỗi ngẫu nhiên |

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra kiểu hoặc kích thước đầu ra | Đầu ra sai vẫn vượt qua | Kiểm tra bất biến và quy tắc nội dung |
| Chỉ dùng một thuộc tính yếu | Bỏ sót nhiều lớp lỗi | Kết hợp các thuộc tính bổ sung |
| Viết expected bằng cùng thuật toán | Lỗi chung giữa sản phẩm và oracle | Dùng đặc tả, bất biến hoặc mô hình độc lập |
| Dùng actual để tự tạo expected | Oracle vòng tròn | Xác định kỳ vọng từ nguồn độc lập |
| Dùng metamorphic relation quá yếu | Hàm sai vẫn thỏa quan hệ | Kết hợp với bất biến trực tiếp và ví dụ chuẩn |
| Generator chỉ sinh dữ liệu dễ | Không kích hoạt vùng biên hoặc trạng thái hiếm | Điều chỉnh phân phối và tạo lớp dữ liệu riêng |
| assume loại dữ liệu khó | Tạo điểm mù không nhận ra | Rà soát tiền đề và tạo property cho đầu vào bị từ chối |
| Shrinker làm dữ liệu mất hợp lệ | Phản ví dụ không còn chứng minh lỗi ban đầu | Giữ invariant của miền khi shrink |
| Tin mọi triển khai tham chiếu | Lỗi chung không bị phát hiện | Đánh giá độc lập và bổ sung bất biến |
| Chỉ nhìn mutation score | Tối ưu con số thay vì giá trị phát hiện lỗi | Phân tích mutant sống sót và mutant tương đương |

## 16. Checklist thiết kế property-based test

- [ ] Thuộc tính bắt nguồn từ hợp đồng hoặc bất biến có nguồn rõ.
- [ ] Miền đầu vào và điều kiện tiền đề được xác định.
- [ ] Không có điều kiện tiền đề vô tình loại dữ liệu quan trọng.
- [ ] Oracle không sao chép thuật toán sản phẩm.
- [ ] Không dùng actual để tự tạo expected một cách vòng tròn.
- [ ] Có ít nhất một triển khai sai giả định để thử sức mạnh thuộc tính.
- [ ] Các thuộc tính bổ sung cho nhau và kiểm tra những khía cạnh khác nhau.
- [ ] Generator tạo dữ liệu thông thường, biên và bất thường trong phạm vi.
- [ ] Các trường hợp quan trọng không phụ thuộc hoàn toàn vào ngẫu nhiên.
- [ ] Shrinker giữ phản ví dụ trong miền hợp lệ.
- [ ] Seed, đầu vào thu nhỏ và phiên bản được lưu khi thất bại.
- [ ] Metamorphic relation có điều kiện áp dụng và sức phân biệt rõ.
- [ ] Reference implementation đủ độc lập nếu được sử dụng.
- [ ] Mutation testing được dùng để rà soát khoảng trống có ý nghĩa.
- [ ] Property truy vết được đến yêu cầu, bất biến và rủi ro.

## Kết luận

PBT chỉ mạnh khi thuộc tính có khả năng phân biệt hành vi đúng với hành vi sai. Assertion đúng hiển nhiên, kiểm tra hình dạng quá yếu hoặc oracle sao chép thuật toán sản phẩm có thể khiến hàng nghìn lần chạy vẫn không phát hiện lỗi. Hãy bắt đầu từ hợp đồng và bất biến độc lập, xác định rõ miền áp dụng, kết hợp các thuộc tính bổ sung, dùng metamorphic relation có căn cứ và kiểm tra sức mạnh bằng các triển khai sai đại diện. Generator và shrinker cần tạo dữ liệu có giá trị và phản ví dụ có thể tái hiện. Khi oracle độc lập và có truy vết, kiểm thử dựa trên thuộc tính mới cung cấp bằng chứng đáng tin cậy về hành vi của hệ thống.
