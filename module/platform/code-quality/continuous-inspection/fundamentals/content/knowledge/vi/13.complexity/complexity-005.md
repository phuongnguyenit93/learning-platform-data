# Quan hệ giữa độ phức tạp, khả năng kiểm thử và rủi ro thay đổi

Độ phức tạp của mã ảnh hưởng trực tiếp đến việc hiểu, kiểm thử và thay đổi phần mềm. Một hàm có nhiều nhánh, điều kiện lồng nhau và trạng thái phụ thuộc khó kiểm tra hết các hành vi hơn một hàm có luồng điều khiển rõ ràng. Khi mã còn phụ thuộc nhiều module hoặc có tác động lan rộng, một thay đổi nhỏ cũng có thể tạo rủi ro ở nhiều nơi.

Trong kiểm tra chất lượng mã liên tục, complexity là một tín hiệu cần đọc cùng coverage, duplication, issue và lịch sử thay đổi. Mục tiêu không phải làm mọi chỉ số complexity bằng không, mà là tìm vùng mã khó hiểu, khó kiểm thử hoặc có phạm vi ảnh hưởng lớn để ưu tiên review và cải tiến. Một con số complexity cao không tự chứng minh có bug; một con số thấp cũng không bảo đảm mã an toàn khi thay đổi.

## 1. Độ phức tạp mã nguồn là gì?

Độ phức tạp mã nguồn (code complexity) mô tả mức độ khó để hiểu cấu trúc và hành vi của chương trình. Độ khó có thể đến từ số nhánh điều khiển, điều kiện kết hợp, mức lồng nhau, số trạng thái, dependency giữa các thành phần hoặc số đường đi cần xem xét khi sửa mã.

Không có một phép đo duy nhất mô tả đầy đủ mọi khía cạnh. Các công cụ phân tích thường cung cấp một hoặc nhiều chỉ số, chẳng hạn:

- **Cyclomatic complexity:** ước lượng số đường đi độc lập trong đồ thị luồng điều khiển.
- **Cognitive complexity:** ước lượng mức nỗ lực cần để đọc và hiểu luồng điều khiển theo quy tắc của công cụ.
- **Nesting depth:** mức lồng nhau của điều kiện, vòng lặp hoặc khối điều khiển.
- **Class/module complexity:** số lượng hoặc tổng complexity của các hàm/phương thức trong một lớp hay module.
- **Coupling/dependency measures:** mức một thành phần phụ thuộc vào các thành phần khác; đây là khía cạnh cấu trúc liên quan đến rủi ro thay đổi, không phải cùng một chỉ số complexity.

Các tên, công thức và ngưỡng cụ thể phụ thuộc ngôn ngữ, analyzer và phiên bản công cụ. Khi đọc dashboard, cần xác định chính xác metric đang hiển thị thay vì gọi chung tất cả là “độ phức tạp”.

## 2. Cyclomatic complexity

Cyclomatic complexity (độ phức tạp chu trình) do Thomas McCabe đề xuất, dựa trên đồ thị luồng điều khiển (control-flow graph). Đồ thị có các nút biểu diễn khối lệnh và các cạnh biểu diễn luồng thực thi giữa chúng.

Với đồ thị luồng điều khiển có `E` cạnh, `N` nút và `P` thành phần liên thông, công thức tổng quát là:

\[
M = E - N + 2P
\]

Với một hàm hoặc đồ thị liên thông đơn, `P = 1`, do đó `M = E - N + 2`. Trong cách tính đơn giản cho một hàm thông thường, có thể xem cyclomatic complexity bắt đầu từ 1 và tăng thêm khi gặp các điểm rẽ nhánh như `if`, `while`, `for`, `case`, `catch` hoặc toán tử điều kiện theo quy tắc của analyzer.

### 2.1. Ví dụ hàm tuyến tính và hàm có nhánh

Hàm không có điểm rẽ nhánh:

```python
def normalize_name(value):
    return value.strip().lower()
```

Theo cách tính phổ biến, hàm có cyclomatic complexity bằng 1. Luồng thực thi không có nhánh điều khiển cần lựa chọn.

Hàm có hai nhánh:

```python
def delivery_fee(distance):
    if distance <= 5:
        return 20000
    return 35000
```

Điểm quyết định `if` làm complexity tăng lên 2. Để kiểm tra hai hướng cơ bản, test cần có trường hợp `distance <= 5` và trường hợp lớn hơn 5.

### 2.2. Nhiều điều kiện và số đường đi

```python
def approve_order(customer, amount, stock_available):
    if customer.active:
        if amount >= 1000 and stock_available:
            return True
    return False
```

Hàm có nhiều điểm quyết định và điều kiện kết hợp. Người viết test cần xem các trường hợp khách hàng không hoạt động, số tiền dưới ngưỡng, tồn kho không đủ và trường hợp tất cả điều kiện đều thỏa. Số test tối thiểu phụ thuộc tiêu chí coverage, cách tính toán tử logic và yêu cầu nghiệp vụ.

Cyclomatic complexity ước lượng số đường đi độc lập cần thiết để bao phủ cấu trúc luồng điều khiển theo mô hình. Nó **không** bằng tổng số tổ hợp đầu vào, không đếm mọi đường đi có thể có và không tự cho biết test đã xác minh đúng kết quả hay chưa. Với nhiều điều kiện nhị phân, số tổ hợp có thể tăng nhanh hơn nhiều so với chỉ số cyclomatic.

### 2.3. Ý nghĩa đối với kiểm thử

Cyclomatic complexity cao thường gợi ý:

- Có nhiều nhánh cần được xem xét trong thiết kế test.
- Dễ bỏ sót trường hợp biên hoặc tổ hợp điều kiện.
- Test có thể khó cô lập vì nhiều nhánh phụ thuộc vào trạng thái chung.
- Khi sửa một điều kiện, cần đánh giá các đường đi liên quan.

Đây là tín hiệu để xem xét kỹ hơn, không phải công thức máy móc cho số test phải viết. Một hàm có complexity 8 không mặc nhiên cần đúng 8 test case; test design còn phụ thuộc điều kiện, miền đầu vào, rủi ro và tiêu chí kiểm thử.

## 3. Cognitive complexity và khả năng đọc hiểu

Cognitive complexity (độ phức tạp nhận thức) hướng đến mức nỗ lực cần để người đọc hiểu luồng điều khiển. Khác với cyclomatic complexity, metric này thường tăng khi có luồng điều khiển lồng nhau sâu hoặc các cấu trúc làm gián đoạn luồng đọc.

Ví dụ:

```javascript
function canSubmit(order, user) {
  if (user) {
    if (user.active) {
      if (order) {
        if (order.total > 0) {
          return true;
        }
      }
    }
  }
  return false;
}
```

Các điều kiện lồng sâu khiến người đọc phải giữ nhiều ngữ cảnh trong đầu. Một cách viết khác có thể làm luồng rõ hơn:

```javascript
function canSubmit(order, user) {
  if (!user || !user.active) return false;
  if (!order || order.total <= 0) return false;
  return true;
}
```

Hai cách viết có thể biểu đạt cùng kết quả với giả định dữ liệu và ngữ nghĩa toán tử tương đương. Cách thứ hai dùng guard clause để xử lý sớm trường hợp không hợp lệ, giảm mức lồng nhau và làm rõ đường đi chính.

Cognitive complexity không có một công thức phổ quát được mọi analyzer triển khai giống nhau. Công cụ có thể áp dụng trọng số cho nesting, break in flow, recursion hoặc cấu trúc khác. Hãy xem tài liệu metric của sản phẩm và dùng cùng một công cụ/phiên bản khi so sánh.

## 4. Nesting depth, coupling và các nguồn khó thay đổi

Một hàm có thể có cyclomatic complexity vừa phải nhưng vẫn khó đọc nếu các khối điều kiện lồng sâu. Ngược lại, một hàm có nhiều nhánh nhưng được chia thành các đoạn rõ ràng, tên tốt và ít trạng thái ẩn có thể dễ kiểm tra hơn.

Ngoài complexity trong một hàm, rủi ro thay đổi còn chịu ảnh hưởng bởi cấu trúc phụ thuộc:

- **Coupling:** thành phần phụ thuộc vào bao nhiêu module, service hoặc abstraction khác.
- **Cohesion:** các trách nhiệm bên trong một module có tập trung quanh một mục đích rõ ràng hay không.
- **Shared mutable state:** nhiều thành phần cùng đọc/ghi trạng thái có thể tạo tương tác khó dự đoán.
- **Side effects:** hàm thay đổi dữ liệu, ghi file, gửi message hoặc gọi dịch vụ ngoài khiến test cần kiểm soát thêm môi trường.
- **Configuration complexity:** hành vi phụ thuộc nhiều flag, biến môi trường hoặc cấu hình runtime.

Các khía cạnh này không thể được suy ra chỉ từ cyclomatic complexity. Khi đánh giá một vùng mã, nên kết hợp metric với sơ đồ dependency, code review, test architecture và hiểu biết nghiệp vụ.

## 5. Độ phức tạp ảnh hưởng đến khả năng kiểm thử như thế nào?

Khả năng kiểm thử (testability) là mức độ dễ dàng để thiết lập đầu vào, kiểm soát điều kiện chạy, quan sát kết quả và cô lập thành phần cần kiểm tra. Mã có nhiều nhánh hoặc dependency ẩn thường làm các bước này khó hơn.

### 5.1. Nhiều nhánh làm tăng số trường hợp cần cân nhắc

Mỗi nhánh mới có thể thêm một hành vi cần xác minh. Với nhiều điều kiện kết hợp, nhóm cần xác định:

- Mỗi điều kiện có thể đúng và sai trong thực tế không?
- Các nhánh có thể kết hợp theo những cách nào?
- Có trường hợp biên như null, rỗng, âm, giới hạn hoặc lỗi dependency không?
- Điều kiện nào ảnh hưởng đến quyền truy cập, tiền, dữ liệu hoặc trạng thái không thể khôi phục?

Coverage giúp phát hiện nhánh chưa được thực thi, nhưng test cần assertion để xác minh kết quả. Một nhánh được chạy qua nhưng không kiểm tra kết quả vẫn là bằng chứng yếu.

### 5.2. Dependency nhiều làm khó cô lập

Nếu một hàm trực tiếp tạo database connection, gọi API, đọc đồng hồ hệ thống và truy cập biến toàn cục, test khó kiểm soát các yếu tố đó. Kết quả có thể phụ thuộc mạng, thời gian, dữ liệu môi trường hoặc thứ tự chạy.

Tiêm dependency (dependency injection), interface rõ ràng và adapter có thể giúp thay thế dependency trong test. Tuy nhiên, không nên tạo abstraction cho mọi thứ nếu nó làm thiết kế phức tạp hơn. Chỉ tách ranh giới khi cần kiểm soát một phụ thuộc hoặc thể hiện một khái niệm ổn định.

### 5.3. Trạng thái và side effect làm test khó lặp lại

Một hàm thay đổi nhiều trạng thái hoặc có nhiều side effect cần test xác minh cả kết quả trả về lẫn các tác động bên ngoài. Nếu trạng thái không được khởi tạo và dọn dẹp rõ, test có thể ảnh hưởng lẫn nhau.

Nên làm cho trạng thái cần thiết trở thành đầu vào rõ ràng, giới hạn side effect ở ranh giới thích hợp và cung cấp cách quan sát kết quả. Test ổn định cần có thể chạy lặp lại trong cùng điều kiện mà không phụ thuộc vào trạng thái còn sót từ lần chạy trước.

### 5.4. Điều kiện lồng nhau làm khó tạo dữ liệu kiểm thử

Một hàm xử lý nhiều loại người dùng, trạng thái đơn hàng, quyền, phương thức thanh toán và vùng địa lý có thể cần nhiều dữ liệu để kích hoạt từng đường đi. Khi các điều kiện được trộn vào một hàm lớn, người viết test khó biết cần thiết lập trường nào và vì sao.

Tách logic theo trách nhiệm, dùng kiểu dữ liệu biểu đạt trạng thái hợp lệ và đặt tên cho các điều kiện nghiệp vụ có thể giúp test dễ đọc hơn. Cần giữ nguyên hành vi và kiểm tra các trường hợp biên khi refactor.

## 6. Các thuộc tính quan trọng của mã dễ kiểm thử

Một thành phần dễ kiểm thử thường có những đặc điểm sau:

| Thuộc tính | Ý nghĩa | Cách hỗ trợ kiểm thử |
|---|---|---|
| Controllability | Có thể thiết lập đầu vào và trạng thái cần thiết | Truyền dependency/clock/config qua giao diện rõ ràng |
| Observability | Có thể quan sát kết quả và side effect | Giá trị trả về, event hoặc trạng thái được công bố rõ |
| Isolation | Có thể kiểm tra một thành phần mà không cần khởi động toàn hệ thống | Tách adapter và dependency ngoài qua interface phù hợp |
| Determinism | Cùng đầu vào và điều kiện cho kết quả ổn định | Kiểm soát thời gian, random, mạng và dữ liệu dùng chung |
| Small responsibility | Thành phần có mục đích hẹp, dễ hiểu | Tách trách nhiệm khi module đang gánh nhiều lý do thay đổi |
| Clear boundaries | Ranh giới giữa logic và I/O rõ ràng | Đưa database, network và filesystem ra adapter |

Các thuộc tính này thường hỗ trợ nhau. Ví dụ, tiêm clock giúp test kiểm soát thời gian (controllability) và làm kết quả ổn định (determinism). Tách API client khỏi business logic giúp cô lập dependency và quan sát cách xử lý lỗi.

## 7. Độ phức tạp và rủi ro thay đổi

Rủi ro thay đổi (change risk) là khả năng một thay đổi gây ra lỗi hoặc tác động không mong muốn, kết hợp với mức độ hậu quả nếu điều đó xảy ra. Có thể dùng mô hình khái niệm:

\[
\text{Rủi ro} \approx \text{Khả năng xảy ra lỗi} \times \text{Mức độ tác động}
\]

Đây là cách suy nghĩ để ưu tiên, không phải công thức định lượng chuẩn cho mọi dự án. Complexity có thể làm tăng khả năng bỏ sót nhánh hoặc hiểu sai hành vi; coupling và blast radius có thể làm tăng mức độ tác động khi thay đổi.

### 7.1. Complexity có thể làm tăng xác suất lỗi

Khi một hàm có nhiều nhánh và trạng thái, người sửa phải hiểu nhiều điều kiện trước khi thay đổi. Một điều kiện mới có thể tương tác với các nhánh cũ. Nếu test không bao phủ hoặc không kiểm tra đầy đủ, lỗi có thể lọt qua.

### 7.2. Coupling có thể mở rộng phạm vi ảnh hưởng

Một thay đổi trong module dùng chung có thể ảnh hưởng nhiều service hoặc nhiều luồng nghiệp vụ. Ngay cả khi hàm thay đổi có complexity thấp, dependency rộng vẫn có thể tạo blast radius lớn.

### 7.3. Thay đổi thường xuyên là một tín hiệu khác

Code churn hoặc change frequency cho biết một file/module thường xuyên thay đổi. Khu vực vừa có complexity cao vừa thay đổi thường xuyên có thể cần ưu tiên review, bổ sung test và refactor. Tuy nhiên, churn cao có thể phản ánh tính năng đang phát triển nhanh chứ không tự chứng minh thiết kế kém.

### 7.4. Tác động nghiệp vụ cần được xem xét

Một hàm complexity cao trong màn hình phụ có thể ít rủi ro hơn một hàm complexity vừa phải xử lý thanh toán, xác thực hoặc phân quyền. Mức độ quan trọng của dữ liệu, số người dùng bị ảnh hưởng, khả năng khôi phục và yêu cầu tuân thủ đều cần được xem xét.

## 8. Xây dựng ma trận ưu tiên vùng mã rủi ro

Không nên xếp hạng chỉ theo complexity. Có thể dùng ma trận định tính để chọn nơi review sâu:

| Complexity | Mức thay đổi | Tác động nghiệp vụ | Ưu tiên xem xét |
|---|---|---|---|
| Cao | Cao | Cao | Rất cao: review kỹ, test theo rủi ro, cân nhắc refactor |
| Cao | Thấp | Cao | Cao: hiểu cấu trúc, bổ sung test trước khi thay đổi lớn |
| Thấp | Cao | Cao | Cao: kiểm tra regression và dependency vì vùng này thay đổi thường xuyên |
| Cao | Cao | Thấp | Trung bình đến cao: xem chi phí bảo trì và khả năng đơn giản hóa |
| Thấp | Thấp | Thấp | Thấp hơn: theo dõi thông thường |

Đây là cách ưu tiên mang tính định hướng. Nhóm cần định nghĩa tiêu chí phù hợp với hệ thống và không biến bảng thành điểm số giả chính xác. Có thể thêm coupling, defect history, coverage, số dependency và khả năng rollback.

### 8.1. Ví dụ ưu tiên

Giả sử có hai vùng:

- `PaymentDecisionEngine`: complexity cao, thay đổi thường xuyên, xử lý quyết định thanh toán và có nhiều dependency.
- `FormatLabel`: complexity trung bình, ít thay đổi, chỉ định dạng nhãn hiển thị.

Ngay cả khi `FormatLabel` có complexity gần bằng, `PaymentDecisionEngine` thường đáng được ưu tiên review và kiểm thử sâu hơn vì tác động nghiệp vụ và phạm vi phụ thuộc lớn hơn.

## 9. Dùng coverage để hiểu rủi ro của mã phức tạp

Coverage cho biết mã nào đã được thực thi trong test, còn complexity cho biết cấu trúc luồng điều khiển có bao nhiêu điểm cần xem xét. Đọc hai chỉ số cùng nhau có thể giúp tìm vùng rủi ro:

| Complexity | Coverage | Cách diễn giải ban đầu |
|---|---|---|
| Cao | Thấp | Ưu tiên điều tra: nhiều nhánh nhưng ít bằng chứng thực thi |
| Cao | Cao | Có nhiều mã được chạy; vẫn cần xem assertion và chất lượng test |
| Thấp | Thấp | Có thể thiếu test cho logic đơn giản hoặc report/scope chưa đúng |
| Thấp | Cao | Tín hiệu tương đối tốt, nhưng vẫn cần đánh giá yêu cầu và hành vi |

Không nên suy ra “coverage cao thì complexity không còn rủi ro”. Test có thể đi qua mọi nhánh nhưng assertion yếu, không kiểm tra side effect hoặc bỏ sót tổ hợp điều kiện. Với logic quan trọng, hãy thiết kế test theo yêu cầu nghiệp vụ và tiêu chí như branch coverage hoặc MC/DC nếu phù hợp.

### 9.1. Test theo đường đi và điều kiện

Với một hàm có nhiều nhánh, bắt đầu bằng cách liệt kê quyết định và kết quả mong đợi. Sau đó tạo test cho các đường đi độc lập và trường hợp biên. Nếu điều kiện kết hợp, cần xác định liệu chỉ cần branch coverage hay cần kiểm tra từng điều kiện con ảnh hưởng đến quyết định.

Không nhất thiết tạo mọi tổ hợp đầu vào nếu số lượng rất lớn. Có thể dùng phân vùng tương đương, boundary value analysis, pairwise testing hoặc property-based testing tùy miền nghiệp vụ. Với vùng rủi ro cao, cần đánh giá tiêu chí kiểm thử mạnh hơn.

## 10. Refactoring để giảm complexity và cải thiện testability

Refactoring là thay đổi cấu trúc nội bộ mà giữ nguyên hành vi bên ngoài theo các hợp đồng đã xác định. Refactor vùng complexity cao nên được thực hiện có test bảo vệ hành vi và từng bước nhỏ để dễ review.

### 10.1. Dùng guard clause để giảm nesting

Trước:

```javascript
function canRefund(order, user) {
  if (order) {
    if (user) {
      if (user.isAdmin || order.ownerId === user.id) {
        if (order.status === "PAID") {
          return true;
        }
      }
    }
  }
  return false;
}
```

Sau:

```javascript
function canRefund(order, user) {
  if (!order || !user) return false;
  if (!(user.isAdmin || order.ownerId === user.id)) return false;
  return order.status === "PAID";
}
```

Cách viết sau làm luồng từ chối rõ ràng hơn và giảm nesting. Trước khi áp dụng cần xác minh không thay đổi cách xử lý null/undefined, thứ tự đánh giá biểu thức hoặc side effect của getter/điều kiện.

### 10.2. Tách hàm theo trách nhiệm

Một hàm lớn có thể vừa kiểm tra quyền, tính phí, ghi database và gửi notification. Tách thành các hàm có mục đích rõ ràng giúp mỗi phần có đầu vào/đầu ra dễ kiểm tra hơn. Tuy nhiên, tách hàm chỉ để giảm điểm complexity mà không tạo ranh giới có ý nghĩa có thể làm luồng xử lý phân tán và khó theo dõi.

### 10.3. Thay chuỗi điều kiện bằng cấu trúc thể hiện quy tắc

Khi có nhiều nhánh dựa trên loại hoặc trạng thái, có thể dùng polymorphism, strategy, lookup table hoặc state machine nếu phù hợp. Chọn cấu trúc giúp quy tắc nghiệp vụ hiển thị rõ. Không nên đưa design pattern phức tạp vào một logic đơn giản.

### 10.4. Tách logic thuần khỏi I/O

Logic thuần (pure function) nhận đầu vào và trả kết quả mà không thay đổi trạng thái bên ngoài. Đưa phần quyết định nghiệp vụ vào hàm thuần có thể giúp test dễ hơn; phần đọc/ghi database, network hoặc clock được đặt ở ranh giới adapter.

### 10.5. Giảm dependency và trạng thái ẩn

Truyền dependency qua constructor hoặc tham số rõ ràng, giới hạn biến toàn cục và tránh chia sẻ mutable state không cần thiết. Điều này giúp test thiết lập môi trường rõ ràng và giảm tác động ngoài dự kiến khi thay đổi.

## 11. Đừng tối ưu metric bằng cách chia nhỏ hình thức

Một hàm có complexity cao có thể được chia thành nhiều hàm nhỏ nhưng tổng độ khó hiểu không giảm nếu luồng điều khiển bị phân tán, tên hàm mơ hồ hoặc trạng thái phải truyền qua nhiều tầng.

Ví dụ, chuyển từng nhánh của một hàm thành helper chỉ để mỗi helper dưới ngưỡng có thể khiến người đọc phải nhảy qua nhiều file để hiểu một quyết định. Chỉ số theo hàm giảm nhưng complexity ở cấp module và chi phí nhận thức có thể không giảm.

Khi refactor, hãy đánh giá:

- Tổng số nhánh và điều kiện có được đơn giản hóa không?
- Mỗi hàm có trách nhiệm và tên rõ không?
- Dependency có giảm hoặc ranh giới có rõ hơn không?
- Test có dễ viết, dễ đọc và ổn định hơn không?
- Người review có hiểu luồng chính mà không phải lần theo quá nhiều helper không?
- Hành vi có được bảo vệ bằng test trước/sau không?

Mục tiêu là giảm độ khó thực tế, không chỉ giảm con số trên dashboard.

## 12. Theo dõi complexity trong CI và quality gate

Scanner có thể đo complexity theo hàm, lớp, file hoặc project. CI có thể hiển thị issue/rule khi một hàm vượt ngưỡng hoặc theo dõi xu hướng trên mã mới.

Một pipeline khái niệm:

```mermaid
flowchart TD
    A[Checkout đúng revision] --> B[Build và test]
    B --> C[Scanner tính complexity]
    C --> D[Liên kết kết quả với source và branch]
    D --> E[So sánh mã mới và baseline]
    E --> F[Đánh giá rule/profile và quality gate]
    F --> G[Hiển thị vị trí phức tạp trong PR]
    G --> H[Review, test bổ sung hoặc refactor]
```

Đây là mô hình khái niệm. Cách đo và nơi xử lý phụ thuộc analyzer/server.

### 12.1. Đặt ngưỡng theo ngữ cảnh

Không có một ngưỡng complexity duy nhất phù hợp cho mọi ngôn ngữ và dự án. Một số công cụ mặc định cảnh báo khi complexity của hàm vượt một giá trị; nhóm có thể điều chỉnh theo quy ước, loại mã và mức rủi ro.

Khi đặt ngưỡng, cần xem:

- Metric là cyclomatic, cognitive hay tổng hợp?
- Đơn vị là function, method, class hay file?
- Rule tính những cấu trúc nào?
- Ngôn ngữ và framework có ảnh hưởng cách đếm không?
- Ngưỡng áp dụng cho mã mới hay toàn bộ mã?
- Cảnh báo có được phân loại severity phù hợp không?

### 12.2. Ưu tiên mã mới

Đặt điều kiện cho mã mới giúp ngăn hàm mới trở nên quá phức tạp, trong khi backlog cũ được xử lý theo kế hoạch. Tuy nhiên, nếu PR sửa một hàm legacy phức tạp, nhóm có thể cân nhắc yêu cầu không làm complexity tăng thêm hoặc cải thiện một phần trong phạm vi thay đổi.

### 12.3. Theo dõi cả function hot spots và xu hướng tổng thể

Một điểm complexity tổng thể có thể che khuất một hàm rất khó hiểu. Nên xem chi tiết function/class hotspots, module ownership và lịch sử thay đổi. Theo dõi xu hướng giúp biết refactor có làm cấu trúc đơn giản hơn hay chỉ chuyển complexity sang nơi khác.

### 12.4. Đọc kết quả cùng các metric khác

| Metric | Câu hỏi hỗ trợ |
|---|---|
| Complexity | Luồng điều khiển và cấu trúc khó hiểu đến mức nào? |
| Coverage | Các phần tử mã nào đã được thực thi trong test? |
| Duplication | Có logic lặp lại ở nhiều vị trí không? |
| Issue/rule findings | Có mẫu lỗi hoặc rủi ro cụ thể nào được phát hiện? |
| Churn/change frequency | Khu vực nào thay đổi thường xuyên? |
| Coupling/dependency | Thay đổi có thể ảnh hưởng tới những thành phần nào? |

Một vùng có complexity cao, coverage thấp, churn cao và nhiều dependency thường đáng được ưu tiên hơn vùng chỉ có một metric cao.

## 13. Quy trình đánh giá một hàm complexity cao

Khi scanner báo một hàm có complexity cao, có thể làm theo các bước:

1. **Xác minh metric:** xem rule, công thức, ngưỡng, phiên bản analyzer và vị trí được báo.
2. **Hiểu mục đích nghiệp vụ:** hàm đang quyết định điều gì, dữ liệu nào quan trọng và hậu quả khi sai là gì?
3. **Đọc luồng điều khiển:** liệt kê nhánh, điều kiện kết hợp, nesting, early return và exception path.
4. **Kiểm tra dependency:** hàm gọi database, network, clock, filesystem hoặc service nào?
5. **Xem test hiện có:** unit/integration test bao phủ nhánh nào, assertion kiểm tra điều gì và test có ổn định không?
6. **Đánh giá phạm vi thay đổi:** hàm/module có thay đổi thường xuyên không, có bao nhiêu thành phần phụ thuộc?
7. **Chọn hành động:** bổ sung test, đơn giản hóa điều kiện, tách trách nhiệm, giảm coupling hoặc ghi nhận lý do giữ nguyên.
8. **Refactor từng bước:** giữ hành vi, chạy test và review diff sau mỗi thay đổi có ý nghĩa.
9. **Phân tích lại:** xác nhận metric, coverage và issue thay đổi đúng như mong đợi trên revision mới.

Không phải mọi cảnh báo complexity đều cần refactor ngay. Với một đoạn mã ổn định, ít thay đổi và đã có test đáng tin cậy, có thể ghi nhận và theo dõi. Với logic quan trọng đang thay đổi, nên ưu tiên cải thiện testability trước khi mở rộng chức năng.

## 14. Ví dụ: ưu tiên cải tiến logic quyết định đơn hàng

Một hàm `evaluateOrder` có các điều kiện về trạng thái tài khoản, giới hạn tín dụng, tồn kho, vùng giao hàng, phương thức thanh toán và khuyến mãi. Scanner báo cyclomatic complexity cao; coverage hiện tại chủ yếu tập trung vào trường hợp đơn hàng hợp lệ.

Nhóm có thể:

- Liệt kê các quyết định và nhánh từ chối đơn hàng.
- Bổ sung test cho tài khoản bị khóa, vượt giới hạn tín dụng, thiếu hàng, vùng không hỗ trợ và thanh toán thất bại.
- Tách các quy tắc ổn định thành hàm có tên như `isCustomerEligible`, `hasAvailableStock` và `isPaymentAllowed`.
- Đưa truy vấn tồn kho và kiểm tra thanh toán ra dependency có thể thay thế trong unit test.
- Giữ một số integration test để xác minh luồng với database và payment adapter.
- Theo dõi complexity theo hàm, coverage branch, lỗi test và số module bị ảnh hưởng.

Sau refactor, điểm complexity của `evaluateOrder` có thể giảm, nhưng nhóm cần kiểm tra tổng thể các helper mới, số dependency và khả năng hiểu luồng. Nếu chỉ chuyển nhánh sang nhiều helper mà không làm rõ trách nhiệm, lợi ích thực tế có thể rất nhỏ.

## 15. Lỗi thường gặp khi diễn giải complexity

| Cách hiểu hoặc dấu hiệu | Vì sao chưa đủ | Cách đánh giá phù hợp |
|---|---|---|
| Complexity cao nghĩa là có bug | Metric đo cấu trúc, không xác nhận lỗi cụ thể | Đọc rule findings, hành vi và test |
| Complexity thấp nghĩa là dễ kiểm thử | Dependency, trạng thái và side effect có thể vẫn phức tạp | Đánh giá controllability, observability và isolation |
| Cyclomatic complexity bằng số tổ hợp đầu vào | Metric ước lượng đường đi độc lập, không liệt kê mọi tổ hợp | Thiết kế test theo nhánh, điều kiện và rủi ro |
| Coverage cao chứng minh hàm phức tạp an toàn | Test có thể thiếu assertion hoặc bỏ sót tổ hợp quan trọng | Xem test intent, assertion và tiêu chí coverage |
| Chia hàm là luôn giảm complexity | Complexity có thể bị chuyển sang helper và luồng bị phân tán | Đánh giá cả function, module và khả năng hiểu |
| Mọi hàm phải dưới cùng một ngưỡng | Ngôn ngữ, trách nhiệm và rủi ro khác nhau | Chọn ngưỡng có cơ sở và tập trung mã mới |
| Complexity là nguyên nhân duy nhất của change risk | Coupling, churn, impact và khả năng khôi phục cũng quan trọng | Kết hợp nhiều tín hiệu và ngữ cảnh nghiệp vụ |

## 16. Checklist review complexity và change risk

- [ ] Đã xác định metric cụ thể: cyclomatic, cognitive, nesting hoặc metric khác.
- [ ] Đã hiểu đơn vị và cách analyzer tính điểm.
- [ ] Đã xem nhánh, điều kiện kết hợp và trạng thái có thể xảy ra.
- [ ] Đã đánh giá test hiện có và assertion, không chỉ phần trăm coverage.
- [ ] Dependency ngoài, side effect và shared state được nhận diện.
- [ ] Có thể thiết lập đầu vào và quan sát kết quả trong test.
- [ ] Đã xem coupling, churn, blast radius và mức độ quan trọng nghiệp vụ.
- [ ] Ưu tiên vùng complexity cao kết hợp coverage thấp hoặc thay đổi thường xuyên.
- [ ] Refactor dựa trên trách nhiệm và ranh giới rõ, không chỉ để hạ metric.
- [ ] Có test bảo vệ hành vi trước và sau thay đổi.
- [ ] Quality gate dùng ngưỡng phù hợp với metric, ngôn ngữ và phạm vi mã mới.
- [ ] Kết quả CI gắn với đúng commit và được đọc cùng các metric liên quan.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Code complexity | Mức độ khó hiểu và khó phân tích cấu trúc/hành vi của mã |
| Cyclomatic complexity | Chỉ số dựa trên số đường đi độc lập trong control-flow graph |
| Cognitive complexity | Chỉ số ước lượng nỗ lực đọc hiểu luồng điều khiển theo quy tắc công cụ |
| Control-flow graph | Đồ thị biểu diễn các khối lệnh và luồng thực thi |
| Nesting depth | Độ sâu lồng nhau của các cấu trúc điều khiển |
| Testability | Mức độ dễ thiết lập, cô lập, chạy và quan sát kết quả kiểm thử |
| Controllability | Khả năng kiểm soát đầu vào và trạng thái của thành phần |
| Observability | Khả năng quan sát kết quả và side effect |
| Isolation | Khả năng kiểm tra thành phần độc lập với dependency ngoài |
| Coupling | Mức độ phụ thuộc giữa các thành phần |
| Cohesion | Mức độ tập trung trách nhiệm bên trong một thành phần |
| Change risk | Khả năng xảy ra lỗi kết hợp với mức độ tác động của lỗi |
| Blast radius | Phạm vi thành phần/người dùng có thể bị ảnh hưởng bởi thay đổi |
| Refactoring | Cải thiện cấu trúc nội bộ mà giữ nguyên hành vi bên ngoài |
| Guard clause | Điều kiện thoát sớm giúp làm rõ trường hợp không tiếp tục xử lý |

Độ phức tạp, khả năng kiểm thử và rủi ro thay đổi có quan hệ chặt chẽ nhưng không thể thay thế nhau. Complexity cao có thể làm tăng số nhánh cần kiểm tra và nỗ lực hiểu mã; dependency, trạng thái và side effect quyết định test có dễ cô lập hay không; coupling, churn và tác động nghiệp vụ ảnh hưởng phạm vi rủi ro. Khi kết hợp complexity với coverage, chất lượng assertion, lịch sử thay đổi và dependency, nhóm có thể ưu tiên đúng vùng cần review, bổ sung test hoặc refactor. Quality gate nên hỗ trợ cải thiện mã mới và cung cấp tín hiệu rõ ràng, không biến một ngưỡng số học thành kết luận duy nhất về chất lượng.
