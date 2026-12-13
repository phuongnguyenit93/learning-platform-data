# Mã trùng trên phần thay đổi và trên toàn dự án

Mã trùng lặp (code duplication) xuất hiện khi cùng một đoạn mã hoặc các đoạn mã rất giống nhau được viết ở nhiều vị trí. Khi một quy tắc nghiệp vụ thay đổi, nhóm có thể phải cập nhật nhiều bản sao; nếu bỏ sót một nơi, các phần của hệ thống có thể hành xử khác nhau. Phân tích duplication giúp nhận diện những vùng mã lặp để nhóm xem xét chi phí bảo trì và cơ hội tái sử dụng.

Trong kiểm tra chất lượng mã liên tục, cần phân biệt **duplication trên phần mã thay đổi** và **duplication trên toàn dự án**. Chỉ số toàn dự án cho thấy bức tranh tích lũy của codebase; chỉ số trên phần thay đổi tập trung vào mã mà PR đang đưa vào. Một dự án có thể có duplication tổng thể cao do mã cũ, trong khi PR mới không tạo thêm bản sao. Ngược lại, tổng thể có thể thấp nhưng một PR nhỏ lại đưa vào một đoạn mã lặp đáng kể.

Hai góc nhìn này bổ sung cho nhau. Nhóm có thể dùng chỉ số trên mã mới để ngăn nợ duplication tăng thêm, đồng thời lập kế hoạch cải thiện mã cũ dựa trên phạm vi và rủi ro thực tế.

## 1. Mã trùng lặp là gì?

Code duplication là sự lặp lại của cấu trúc mã, câu lệnh hoặc logic tương tự ở nhiều vị trí. Mức độ giống nhau có thể từ bản sao gần như nguyên văn đến các đoạn có cùng cấu trúc nhưng khác tên biến, hằng số hoặc một số câu lệnh.

Ví dụ, hai hàm xử lý phí giao hàng có cùng chuỗi bước: kiểm tra địa chỉ, lấy khoảng cách, áp dụng ngưỡng và tính phí. Nếu hai hàm được sao chép rồi chỉnh sửa riêng, một thay đổi về ngưỡng có thể chỉ được cập nhật ở một nơi.

```javascript
function calculateStandardDelivery(distance) {
  if (distance <= 5) return 20000;
  if (distance <= 15) return 35000;
  return 50000;
}

function calculateExpressDelivery(distance) {
  if (distance <= 5) return 30000;
  if (distance <= 15) return 45000;
  return 60000;
}
```

Hai hàm có cấu trúc gần giống nhau nhưng mức phí khác nhau. Đây có thể là duplication đáng xem xét nếu khác biệt chỉ là tham số có thể cấu hình. Tuy nhiên, việc tách thành một hàm dùng chung chỉ phù hợp khi hai chính sách thực sự có cùng quy tắc và cùng vòng đời thay đổi. Nếu phí tiêu chuẩn và phí nhanh được quản lý bởi hai chính sách độc lập, một abstraction chung có thể làm mã khó hiểu hơn.

## 2. Các dạng mã trùng thường gặp

Các công cụ phát hiện clone (clone detection) thường tìm những đoạn mã có mức tương đồng vượt qua một ngưỡng. Cách phân loại phổ biến trong nghiên cứu clone giúp hình dung các dạng trùng, nhưng tên gọi và khả năng phát hiện cụ thể phụ thuộc analyzer.

| Dạng clone | Đặc điểm | Ví dụ khái quát |
|---|---|---|
| Type 1 – gần như giống hệt | Khác biệt nhỏ về khoảng trắng, định dạng hoặc comment | Hai khối lệnh giống nhau nhưng formatter trình bày khác |
| Type 2 – giống cấu trúc | Có thể khác tên biến, tên hàm hoặc literal | `total = price * rate` và `amount = cost * taxRate` |
| Type 3 – gần giống một phần | Có thêm, bớt hoặc chỉnh sửa một số câu lệnh | Hai hàm cùng luồng xử lý nhưng một hàm có thêm bước kiểm tra |
| Type 4 – tương đương hành vi | Cấu trúc khác nhau nhưng có thể thực hiện hành vi tương đương | Hai thuật toán khác cú pháp nhưng cùng kết quả trong một miền đầu vào |

Nhiều công cụ phân tích mã tĩnh chủ yếu phát hiện các dạng trùng dựa trên token, câu lệnh hoặc cấu trúc cú pháp. Không nên giả định scanner thông thường có thể chứng minh hai đoạn mã khác cú pháp là tương đương về ngữ nghĩa. Khi cần xác định tương đương hành vi, phải xem xét thuật toán, đầu vào, trạng thái và điều kiện thực thi.

### 2.1. Clone block, duplicated lines và duplication percentage

Một báo cáo có thể mô tả:

- **Clone block:** một vùng mã được xem là trùng với một hay nhiều vùng khác.
- **Duplicated lines:** số dòng được công cụ tính là thuộc các vùng trùng.
- **Duplicated blocks:** số nhóm hoặc đoạn clone được nhận diện.
- **Duplication percentage/density:** tỷ lệ dòng mã trùng trên tổng số dòng thuộc phạm vi đo.

Các công cụ có thể đếm theo token, câu lệnh, dòng hoặc block; quy tắc tính dòng trùng cũng có thể khác nhau. Vì vậy, cần dùng định nghĩa và số liệu do cùng một analyzer cung cấp khi so sánh. Không nên tự suy ra duplicated lines chỉ bằng cách đếm số dòng trong một ảnh chụp màn hình hoặc cộng số block nếu các block chồng lặp.

## 3. Vì sao cần xem duplication ở hai phạm vi?

### 3.1. Duplication trên toàn dự án

Chỉ số toàn dự án (overall/project duplication) đo mức mã trùng trong phạm vi source được cấu hình của project tại một revision. Nó cho biết nợ duplication đang tồn tại trong codebase và giúp nhận diện module có nhiều vùng lặp.

Chỉ số này hữu ích cho:

- Theo dõi xu hướng chất lượng cấu trúc mã qua nhiều phiên bản.
- Xác định module hoặc thư mục có nhiều đoạn clone.
- Lập kế hoạch refactor và giảm chi phí bảo trì.
- Đánh giá ảnh hưởng tích lũy của nhiều thay đổi trong thời gian dài.

Tuy nhiên, chỉ số tổng thể có thể bị chi phối bởi lượng mã cũ. Một PR nhỏ làm tăng duplication ở một module có thể không khiến tỷ lệ toàn dự án thay đổi đáng kể.

### 3.2. Duplication trên mã mới hoặc phần thay đổi

Chỉ số trên mã mới (new-code duplication) tập trung vào phần mã được xác định là mới theo baseline của công cụ. Tùy sản phẩm, phạm vi này có thể được xác định từ diff của PR, reference branch, previous version hoặc một mốc thời gian.

Chỉ số này hữu ích cho:

- Ngăn PR tạo thêm bản sao không cần thiết.
- Đưa điều kiện duplication vào quality gate cho mã mới.
- Review những clone block vừa được thêm hoặc sửa.
- Đánh giá tác động của thay đổi mà không buộc PR xử lý toàn bộ nợ cũ.

Không phải mọi thay đổi dòng đều được tính giống nhau. Một công cụ có thể coi dòng mới thêm hoặc sửa là new code; một công cụ khác dùng SCM diff, merge base hoặc cách xác định riêng. Hãy xác minh định nghĩa new code đang áp dụng.

### 3.3. Hai phạm vi trả lời hai câu hỏi khác nhau

| Phạm vi | Câu hỏi chính | Cách sử dụng |
|---|---|---|
| Toàn dự án | Codebase hiện có bao nhiêu duplication? | Theo dõi nợ chất lượng và lập kế hoạch refactor |
| Mã mới/phần thay đổi | PR hiện tại có đưa thêm duplication vào không? | Review PR và đánh giá quality gate |

Một dự án có thể có duplication tổng thể 18% nhưng PR mới chỉ có 1%. Điều này cho thấy PR hiện tại ít tạo thêm mã trùng, nhưng không có nghĩa nợ cũ đã được xử lý. Ngược lại, một dự án có duplication tổng thể 2% vẫn có thể có PR với 14% mã mới bị trùng; tỷ lệ nhỏ ở toàn dự án không nên che khuất vấn đề mới.

## 4. Cách tính duplication percentage

Một công thức khái quát thường dùng là:

\[
\text{Duplication \%} = \frac{\text{Số dòng được tính là trùng}}{\text{Tổng số dòng thuộc phạm vi đo}} \times 100\%
\]

Tử số và mẫu số phải thuộc cùng phạm vi, cùng revision và cùng định nghĩa đếm. Công cụ có thể dùng số dòng có thể phân tích, executable statements, token hoặc một đơn vị khác thay cho LOC thuần túy.

### 4.1. Ví dụ trên toàn dự án

Giả sử project có 40.000 dòng mã thuộc phạm vi đo và analyzer xác định 4.800 dòng là duplicated lines:

\[
\frac{4.800}{40.000} \times 100\% = 12\%
\]

Duplication toàn dự án là 12% theo định nghĩa của analyzer. Con số này mô tả tỷ lệ dòng được tính là trùng, không có nghĩa 12% chức năng của hệ thống là dư thừa hoặc có lỗi.

### 4.2. Ví dụ trên phần mã mới

Một PR thêm 240 dòng mã mới. Analyzer xác định 36 dòng trong phạm vi mã mới thuộc các clone block:

\[
\frac{36}{240} \times 100\% = 15\%
\]

Duplication trên mã mới là 15%. Nếu quality gate đặt ngưỡng tối đa 5%, điều kiện này sẽ không đạt. Ngưỡng 5% chỉ là ví dụ; cần dùng chính sách thực tế của dự án.

### 4.3. Không cộng phần trăm của từng module

Nếu module có quy mô khác nhau, không lấy trung bình cộng đơn giản các tỷ lệ duplication để đại diện cho toàn project. Khi cùng một định nghĩa và phạm vi không chồng lặp, tỷ lệ tổng hợp được tính từ tổng duplicated lines chia tổng LOC tương ứng.

Ví dụ:

| Module | Dòng trùng | Tổng dòng trong phạm vi | Duplication |
|---|---:|---:|---:|
| `catalog` | 600 | 10.000 | 6% |
| `order` | 900 | 30.000 | 3% |
| **Toàn dự án** | **1.500** | **40.000** | **3,75%** |

Tỷ lệ tổng hợp là `1.500 / 40.000 = 3,75%`, không phải trung bình cộng 4,5%. Nếu các module dùng chung source hoặc phạm vi bị overlap, cần loại trùng trước khi tổng hợp hoặc dùng cơ chế aggregate chính thức của công cụ.

## 5. Cách hiểu duplication trên phần thay đổi

Đây là phần dễ gây nhầm lẫn nhất vì một clone có thể gồm một đoạn mã mới và một đoạn mã đã tồn tại.

### 5.1. Mã mới trùng với mã cũ

Giả sử một PR thêm một hàm xử lý xác thực gần giống hàm đã có trong `LegacyValidator`. Clone pair có một phía nằm trong phần mã mới và phía còn lại thuộc mã cũ.

Trong đánh giá mã mới, điều cần biết là phần mã được thêm vào có lặp với codebase hiện hữu hay không. Nhiều công cụ chỉ tính phần dòng thuộc new code vào new-code duplication, thay vì tính cả hai phía của clone pair. Tuy nhiên, cách xử lý cụ thể phụ thuộc analyzer và định nghĩa new code.

Khi đọc kết quả, cần kiểm tra cả hai vị trí: vị trí mới cho biết PR vừa thêm gì; vị trí cũ cho biết logic nào có thể được tái sử dụng hoặc cần xem lại. Không nên cho rằng cả hai phía đều thuộc PR chỉ vì chúng tạo thành một clone pair.

### 5.2. Hai bản sao đều được thêm trong cùng PR

Nếu PR thêm hai khối mã tương tự ở hai file mới, cả hai có thể thuộc phạm vi new code. Tùy cách analyzer tính duplicated lines, số dòng ở một hoặc cả hai phía có thể được tính vào tử số. Không nên tự giả định quy tắc đếm một phía hay hai phía; hãy xem tài liệu và ví dụ báo cáo của công cụ.

### 5.3. PR sửa một khối mã cũ khiến nó giống khối khác hơn

Một PR có thể thay đổi mã cũ và làm hai khối trở nên giống nhau. Công cụ có thể xem các dòng được sửa là new code, hoặc xác định clone dựa trên block hiện tại. Vì vậy, một thay đổi nhỏ có thể làm new-code duplication tăng dù phần lớn đoạn mã đã tồn tại trước đó.

Hãy xem diff và hai clone locations để xác định chính xác phần nào được thêm/sửa và phần nào chỉ là ngữ cảnh cũ.

### 5.4. Rename, move và refactor

Khi di chuyển file, đổi tên symbol hoặc refactor cấu trúc, công cụ có thể ghép cặp clone khác trước do thay đổi đường dẫn, fingerprint hoặc cú pháp. Kết quả new-code duplication có thể thay đổi dù logic tương tự vẫn còn. Cần xác minh bằng diff, SCM metadata và chi tiết clone block.

## 6. Ví dụ so sánh hai phạm vi trên cùng một project

Giả sử một project có 50.000 LOC, trong đó 6.000 dòng được tính là trùng. Một PR thêm 300 LOC và có 45 dòng mới nằm trong clone block.

| Chỉ số | Tử số | Mẫu số | Kết quả |
|---|---:|---:|---:|
| Duplication toàn dự án | 6.000 | 50.000 | 12% |
| Duplication trên mã mới của PR | 45 | 300 | 15% |

Hai tỷ lệ không mâu thuẫn. Tỷ lệ tổng thể được tính trên toàn bộ project; tỷ lệ mã mới chỉ xem phần mã mới. PR đang có duplication cao hơn mức tổng thể, dù đóng góp vào số dòng trùng toàn project còn nhỏ.

Giả sử sau đó nhóm refactor một module cũ, làm duplicated lines toàn dự án giảm còn 5.000 trên 50.000 LOC, trong khi PR mới không thay đổi. Overall duplication giảm còn 10%, nhưng new-code duplication của PR vẫn là 15%. Đây là kết quả hợp lý: refactor mã cũ cải thiện bức tranh tổng thể, nhưng không làm thay đổi chất lượng của phần mã mới trong PR đó.

## 7. Vì sao duplication có thể gây rủi ro?

Mã trùng không tự động là bug. Rủi ro xuất hiện khi các bản sao cần được thay đổi cùng nhau nhưng không có cơ chế bảo đảm đồng bộ.

### 7.1. Logic bị lệch theo thời gian

Khi quy tắc nghiệp vụ thay đổi, một bản sao có thể được cập nhật còn bản khác bị bỏ sót. Kết quả là cùng một hành động nhưng hệ thống xử lý khác nhau ở các luồng khác nhau.

### 7.2. Chi phí sửa lỗi tăng

Một lỗi nằm trong nhiều bản sao cần được tìm và sửa ở nhiều nơi. Nếu nhóm chỉ sửa vị trí đầu tiên được cảnh báo, những vị trí còn lại có thể tiếp tục gây lỗi.

### 7.3. Test và review phải lặp lại

Nhiều bản sao làm tăng số vị trí cần review và kiểm thử. Một thay đổi chung có thể cần nhiều test tương tự để bảo đảm mọi nơi vẫn nhất quán.

### 7.4. Rủi ro bảo mật hoặc kiểm tra dữ liệu không đồng nhất

Nếu logic xác thực, phân quyền hoặc lọc đầu vào được sao chép, một bản sao có thể nhận bản vá bảo mật trong khi bản khác vẫn dùng cách xử lý cũ. Đây là lý do các clone trong vùng nhạy cảm cần được xem xét theo rủi ro, không chỉ theo tỷ lệ.

## 8. Khi nào duplication có thể chấp nhận được?

Không phải mọi đoạn mã giống nhau đều cần trích xuất thành abstraction chung. Có những trường hợp duplication có chủ đích giúp giảm coupling và giữ các thành phần độc lập.

Có thể cân nhắc giữ mã lặp khi:

- Hai đoạn mã thuộc hai miền nghiệp vụ khác nhau và dự kiến thay đổi độc lập.
- Việc tạo abstraction chung đòi hỏi nhiều tham số hoặc nhánh điều kiện làm API khó hiểu.
- Đoạn mã rất nhỏ, ổn định và chi phí bảo trì thấp.
- Mã được sinh tự động và nguồn sinh mới là nơi cần quản lý.
- Việc dùng chung tạo phụ thuộc không mong muốn giữa các module hoặc nhóm.

Ngược lại, nên xem xét refactor khi các đoạn mã có cùng ý nghĩa nghiệp vụ, cùng quy tắc thay đổi và cần được sửa đồng thời. Quyết định cần dựa trên ngữ cảnh, không chỉ dựa vào việc scanner đánh dấu clone.

## 9. Cách review một clone block

Khi scanner báo duplication, hãy mở cả hai hoặc nhiều vị trí liên quan và xem xét:

1. **Ý nghĩa nghiệp vụ:** các đoạn mã có giải quyết cùng một vấn đề không?
2. **Điều kiện đầu vào:** chúng có cùng giả định, validation và quy tắc biên không?
3. **Hành vi đầu ra:** kết quả và side effect có cần giống nhau không?
4. **Vòng đời thay đổi:** khi một quy tắc thay đổi, các đoạn có cần cập nhật cùng lúc không?
5. **Ranh giới module:** các đoạn có thuộc cùng tầng hoặc cùng bounded context không?
6. **Khả năng kiểm thử:** có thể tạo abstraction chung mà vẫn kiểm tra hành vi độc lập không?
7. **Chi phí abstraction:** giải pháp dùng chung có đơn giản hơn việc giữ hai đoạn mã không?

Sau review, có thể quyết định trích xuất hàm, tạo module dùng chung, parameterize phần khác biệt, giữ duplication có chủ đích hoặc ghi nhận ngoại lệ theo quy trình. Không nên refactor chỉ để làm tỷ lệ giảm nếu kết quả là abstraction khó hiểu hơn.

## 10. Các cách giảm duplication

### 10.1. Trích xuất hàm hoặc phương thức

Khi nhiều hàm lặp lại cùng một nhóm thao tác, có thể đưa phần chung vào hàm riêng và truyền dữ liệu khác nhau qua tham số.

```javascript
function calculateDeliveryFee(distance, baseFee, middleFee, longFee) {
  if (distance <= 5) return baseFee;
  if (distance <= 15) return middleFee;
  return longFee;
}

function calculateStandardDelivery(distance) {
  return calculateDeliveryFee(distance, 20000, 35000, 50000);
}

function calculateExpressDelivery(distance) {
  return calculateDeliveryFee(distance, 30000, 45000, 60000);
}
```

Ví dụ này giảm phần logic điều kiện bị lặp. Trước khi áp dụng, cần xác minh các chính sách có cùng quy tắc về ngưỡng, đơn vị khoảng cách, giá trị âm và trường hợp dữ liệu không hợp lệ.

### 10.2. Tạo module hoặc thư viện dùng chung

Nếu nhiều service thực sự cần cùng một quy tắc, có thể chuyển logic vào thư viện dùng chung. Cần quản lý phiên bản, dependency và quyền sở hữu để thay đổi thư viện không tạo coupling hoặc rủi ro phát hành ngoài dự kiến.

### 10.3. Dùng cấu hình hoặc bảng dữ liệu cho phần khác biệt

Nếu các đoạn mã có cùng thuật toán nhưng khác ngưỡng, tỷ lệ hoặc nhãn, có thể đưa phần khác biệt vào cấu hình hoặc bảng dữ liệu. Cách này phù hợp khi dữ liệu có cấu trúc rõ và cần được quản lý riêng.

### 10.4. Dùng template hoặc code generation khi phù hợp

Trong một số hệ thống, mã lặp được sinh từ schema hoặc template. Khi đó, sửa nguồn template hoặc generator có thể bền vững hơn sửa trực tiếp các file sinh ra. Cần phân loại generated code đúng trong phạm vi phân tích và vẫn kiểm tra artifact nếu nó ảnh hưởng đến sản phẩm.

### 10.5. Không tạo abstraction quá tổng quát

Một abstraction có quá nhiều tham số, cờ boolean hoặc nhánh đặc biệt có thể khó đọc hơn hai đoạn mã riêng. Hãy ưu tiên abstraction thể hiện một khái niệm nghiệp vụ ổn định và có tên rõ nghĩa. Nếu hai đoạn mã chỉ giống cú pháp nhưng khác mục đích, giữ riêng có thể là quyết định tốt hơn.

## 11. Đo duplication trong CI và pull request

Một pipeline kiểm tra duplication thường gồm:

```mermaid
flowchart TD
    A[Checkout đúng revision và baseline] --> B[Build và chuẩn bị source]
    B --> C[Scanner phát hiện clone blocks]
    C --> D[Tính measures toàn project]
    C --> E[Xác định phần clone thuộc mã mới]
    D --> F[Publish project duplication]
    E --> G[Publish new-code duplication]
    F --> H[Quality gate và dashboard]
    G --> H
    H --> I[PR review và xử lý clone]
```

Đây là mô hình khái niệm. Cách scanner xác định clone, tính số dòng và liên kết PR phụ thuộc công cụ.

### 11.1. Phạm vi source nhất quán

Duplication chỉ có thể so sánh có ý nghĩa nếu các lần chạy dùng cùng quy tắc về production source, test source, generated code, vendor và exclusions. Nếu lần này tính thư mục `generated/` nhưng lần sau loại bỏ, tỷ lệ có thể thay đổi đáng kể mà không phải do refactor.

### 11.2. Baseline và lịch sử Git

New-code duplication thường phụ thuộc baseline hoặc SCM diff. CI cần checkout đúng commit, cung cấp reference branch và đủ lịch sử theo yêu cầu analyzer. Nếu baseline sai, clone có thể được phân loại sai giữa mã mới và mã cũ.

### 11.3. Scanner và kết quả server

Scanner có thể phát hiện clone tại runner rồi gửi measures lên server. Nếu xử lý bất đồng bộ, CI cần chờ server hoàn tất trước khi đọc quality gate. Upload thành công không có nghĩa duplication gate đã đạt.

### 11.4. Giữ bằng chứng của lần chạy

Nên lưu commit SHA, branch, project key, scanner version, scope/exclusions, baseline và task ID. Khi duplication thay đổi đột ngột, metadata này giúp phân biệt source change, baseline shift và configuration change.

## 12. Đặt quality gate cho duplication

Quality gate có thể đặt điều kiện trên duplication tổng thể hoặc trên mã mới. Hai cách có mục tiêu khác nhau.

### 12.1. Gate trên mã mới

Gate trên mã mới giúp ngăn PR tạo thêm duplication. Ví dụ, nhóm có thể đặt mức tối đa 5% duplication trên phần mã mới. Ngưỡng cụ thể cần dựa trên hiện trạng, độ tin cậy của công cụ và loại dự án.

Ưu điểm là PR không phải xử lý toàn bộ duplication lịch sử mới được merge. Nhóm có thể giữ nợ cũ trong backlog và yêu cầu thay đổi mới không làm tình hình xấu thêm.

### 12.2. Gate trên toàn dự án

Gate tổng thể có thể phù hợp khi project đã có baseline ổn định và nhóm muốn giữ tỷ lệ không vượt ngưỡng. Tuy nhiên, nếu codebase đã có duplication cao, gate này có thể chặn cả PR không làm tăng duplication. Khi đó, cần chính sách chuyển tiếp hoặc mục tiêu giảm dần có kế hoạch.

### 12.3. Không dùng tỷ lệ duy nhất làm toàn bộ quyết định

Một clone nhỏ trong code hiếm dùng có thể ít rủi ro hơn clone trong logic phân quyền hoặc tính tiền. Quality gate có thể kiểm tra tỷ lệ, nhưng review cần xem loại mã, severity/risk, số vị trí và khả năng thay đổi đồng bộ.

Không nên loại trừ thư mục hoặc tắt rule chỉ để làm gate pass. Nếu duplication là có chủ đích, ghi rõ lý do và phạm vi theo quy trình ngoại lệ.

## 13. Ví dụ xử lý duplication trong PR

Một PR thêm hai endpoint mới. Scanner phát hiện:

- Một clone block mới trong endpoint thứ hai tương tự endpoint thứ nhất.
- Một clone block trong endpoint mới tương tự helper đã có từ trước.
- Overall duplication của project là 7%, còn new-code duplication của PR là 11%.

Nhóm review theo trình tự:

1. Mở các vị trí clone để xác định phần nào nằm trong PR và phần nào là mã cũ.
2. Kiểm tra hai endpoint có cùng quy tắc nghiệp vụ hay chỉ giống cấu trúc bề ngoài.
3. Xem helper hiện hữu có API phù hợp và thuộc đúng module sở hữu không.
4. Nếu logic thực sự dùng chung, trích xuất hoặc gọi helper và bổ sung test cho các trường hợp khác biệt.
5. Nếu hai endpoint cần thay đổi độc lập, ghi nhận lý do giữ riêng và đánh giá xem có cách giảm duplication an toàn hơn không.
6. Chạy lại test và scanner trên commit mới.
7. Xác nhận new-code duplication thay đổi do refactor, không phải do baseline hoặc exclusions.

Trong ví dụ, tỷ lệ tổng thể 7% cung cấp bối cảnh về codebase; tỷ lệ 11% trên mã mới cho biết PR hiện tại cần được xem xét. Hai số liệu không nên thay thế nhau.

## 14. Lỗi thường gặp khi đọc số liệu duplication

| Dấu hiệu hoặc cách hiểu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Overall duplication giảm nhưng PR vẫn fail | Mã mới có tỷ lệ trùng cao | Xem new-code duplication và clone locations của PR |
| New-code duplication giảm sau khi đổi baseline | Phạm vi mã mới thay đổi | Đối chiếu reference branch, merge base và new code definition |
| Tỷ lệ tăng sau khi bật analyzer version mới | Thuật toán hoặc ngưỡng phát hiện thay đổi | So sánh phiên bản scanner và quy tắc clone |
| Tỷ lệ giảm sau khi thêm generated code | Mẫu số hoặc exclusions thay đổi | Kiểm tra source inventory và cách tính denominator |
| Một clone pair bị tính thành nhiều block | Block overlap hoặc cách công cụ nhóm clone | Xem định nghĩa duplicated lines/blocks của analyzer |
| Cùng logic nhưng không được phát hiện | Công cụ không hỗ trợ loại clone đó hoặc ngưỡng quá cao | Kiểm tra khả năng analyzer và review thủ công |
| Clone ở nhiều module bị đếm trùng | Shared source hoặc project scope overlap | Kiểm tra project mapping và aggregate configuration |
| Tỷ lệ tổng thể che khuất module yếu | Module lớn có tỷ lệ thấp làm loãng số tổng hợp | Xem duplication theo module và vị trí rủi ro cao |

Khi số liệu thay đổi, hãy kiểm tra source diff, baseline, scanner version, rule/configuration, source scope và exclusions trước khi kết luận nhóm đã cải thiện hoặc suy giảm.

## 15. Checklist review duplication

- [ ] Đã phân biệt duplication toàn dự án với duplication trên mã mới.
- [ ] Đã hiểu cách analyzer định nghĩa clone block và duplicated lines.
- [ ] Tử số và mẫu số thuộc cùng scope, revision và định nghĩa đo.
- [ ] Đã xác định baseline/reference branch dùng để phân loại new code.
- [ ] Đã xem cả vị trí mã mới và vị trí clone tương ứng.
- [ ] Không gộp hai đoạn chỉ vì chúng giống cú pháp nhưng khác ý nghĩa nghiệp vụ.
- [ ] Đã xem xét module ownership và vòng đời thay đổi của logic.
- [ ] Generated code, vendor, test source và exclusions được xử lý nhất quán.
- [ ] Số liệu theo module được xem cùng số tổng hợp khi cần.
- [ ] Gate trên mã mới và gate toàn dự án được phân biệt rõ.
- [ ] Refactor có test bảo vệ hành vi trước/sau.
- [ ] Không tắt rule hoặc loại trừ mã chỉ để làm tỷ lệ giảm.
- [ ] Kết quả sau thay đổi gắn với đúng commit và task phân tích.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Code duplication | Mã lặp lại hoặc có cấu trúc rất giống nhau ở nhiều vị trí |
| Clone detection | Kỹ thuật phát hiện các đoạn mã tương tự |
| Clone block | Một vùng mã được nhận diện là trùng với vùng khác |
| Duplicated lines | Số dòng được công cụ tính là thuộc vùng mã trùng |
| Duplication percentage | Tỷ lệ dòng trùng trên tổng dòng thuộc phạm vi đo |
| Overall duplication | Duplication được tính trên toàn bộ project scope |
| New-code duplication | Duplication được tính trên phần mã mới theo baseline |
| Clone pair | Cặp vùng mã được nhận diện có mức tương đồng |
| Source scope | Tập tệp được đưa vào phân tích |
| Baseline | Mốc xác định phần mã mới và mã hiện hữu |
| Refactoring | Cải thiện cấu trúc mã mà giữ nguyên hành vi bên ngoài |
| Generated code | Mã được sinh tự động từ template, schema hoặc công cụ |

Duplication trên toàn dự án cho biết nợ mã trùng đang tồn tại; duplication trên phần thay đổi cho biết PR hiện tại có đưa thêm đoạn mã lặp vào codebase hay không. Để diễn giải đúng, cần dùng cùng định nghĩa clone, scope và baseline, xem cả hai phía của clone pair và đánh giá ý nghĩa nghiệp vụ trước khi refactor. Khi CI theo dõi riêng hai phạm vi và quality gate tập trung vào mã mới, nhóm có thể ngăn duplication tăng thêm trong khi vẫn lập kế hoạch xử lý nợ cũ theo rủi ro và bằng chứng.
