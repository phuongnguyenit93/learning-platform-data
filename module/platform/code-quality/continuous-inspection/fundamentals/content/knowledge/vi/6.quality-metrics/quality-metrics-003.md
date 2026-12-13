# Số dòng mã, số lớp, số phương thức và ảnh hưởng của quy mô

Trong đánh giá chất lượng mã liên tục, các chỉ số quy mô giúp nhóm hiểu codebase đang lớn đến đâu, thay đổi mới làm tăng hoặc giảm bao nhiêu mã và phần trách nhiệm được phân bố giữa các lớp, phương thức như thế nào. Ba số liệu thường gặp là số dòng mã (Lines of Code - LOC), số lớp và số phương thức.

Các số liệu này dễ thu thập và hữu ích khi theo dõi xu hướng qua commit, pull request (PR) và CI. Tuy nhiên, chúng chỉ mô tả kích thước hoặc cấu trúc ở một mức nhất định. Nhiều dòng mã không tự động đồng nghĩa với chất lượng thấp; ít dòng mã cũng không chứng minh thiết kế tốt. Cần đọc chúng cùng complexity, duplication, coverage, cấu trúc phụ thuộc và ngữ cảnh nghiệp vụ để đưa ra nhận định có căn cứ.

## 1. Vì sao cần đo quy mô mã nguồn?

Quy mô ảnh hưởng tới cách nhóm phát triển đọc, kiểm tra, thay đổi và bảo trì phần mềm. Một module lớn có thể cần nhiều thời gian hơn để tìm đúng vị trí xử lý, hiểu các mối liên hệ và xác định phạm vi ảnh hưởng. Một lớp có quá nhiều trách nhiệm hoặc một phương thức chứa nhiều nhánh xử lý có thể làm tăng tải nhận thức khi review và kiểm thử.

Các chỉ số quy mô giúp trả lời một số câu hỏi thực tế:

- Codebase hoặc module đang tăng trưởng nhanh hay ổn định?
- PR mới thêm bao nhiêu dòng mã, lớp và phương thức? Phần nào bị xóa hoặc thay thế?
- Một số lớp hoặc phương thức có lớn bất thường so với phần còn lại không?
- Quy mô đang tập trung vào một vài lớp lớn hay được chia thành nhiều thành phần nhỏ?
- Một lần tái cấu trúc có làm thay đổi cách phân chia trách nhiệm không?
- Khu vực nào nên được xem xét thêm về complexity, duplication, test coverage hoặc khả năng bảo trì?

Trong phạm vi đánh giá chất lượng liên tục, mục đích chính là tạo thêm bằng chứng để thảo luận và ưu tiên cải tiến. Không nên dùng số dòng mã hoặc số lớp như thước đo năng suất cá nhân, vì số lượng mã được viết không phản ánh trực tiếp giá trị hay độ khó của công việc.

## 2. Số dòng mã (Lines of Code - LOC)

**LOC** là chỉ số đếm số dòng trong mã nguồn. Đây là cách đo quy mô trực quan, nhưng kết quả phụ thuộc vào định nghĩa “một dòng mã” mà công cụ sử dụng.

### Các cách đếm phổ biến

- **Physical LOC:** đếm dòng vật lý trong tệp, thường bao gồm dòng mã, dòng comment và dòng trống tùy cấu hình.
- **Source Lines of Code (SLOC):** thường đếm các dòng có nội dung mã nguồn, loại trừ dòng trống và có thể loại trừ comment.
- **Logical LOC:** đếm câu lệnh hoặc đơn vị logic theo quy tắc của ngôn ngữ. Một câu lệnh có thể trải qua nhiều dòng vật lý; ngược lại, một dòng vật lý có thể chứa nhiều câu lệnh.
- **Added/Deleted LOC:** số dòng thêm vào và xóa đi trong một thay đổi, thường lấy từ diff của commit hoặc PR.

Không có một cách đếm duy nhất phù hợp cho mọi mục đích. Ví dụ, đoạn mã sau có nhiều dòng vật lý nhưng chỉ chứa một câu lệnh gán:

```javascript
const total = items
  .filter((item) => item.active)
  .reduce((sum, item) => sum + item.price, 0);
```

Nếu một công cụ đếm physical LOC, đoạn trên có bốn dòng mã. Nếu công cụ đếm câu lệnh logic, kết quả có thể là một đơn vị. Vì vậy, khi so sánh số liệu, nhóm cần biết công cụ đang đo loại LOC nào.

### Những gì có thể làm LOC tăng hoặc giảm

LOC có thể tăng khi thêm tính năng, xử lý lỗi, kiểm thử, tài liệu nội tuyến hoặc mã cấu hình. LOC có thể giảm khi xóa mã chết, hợp nhất logic trùng lặp, đơn giản hóa thuật toán hoặc chuyển một phần chức năng sang thư viện dùng chung.

Số dòng cũng có thể thay đổi mạnh mà hành vi không đổi, chẳng hạn khi chạy formatter, đổi quy tắc xuống dòng hoặc chuyển đổi giữa cú pháp rút gọn và cú pháp tường minh. Ngược lại, một thay đổi logic quan trọng đôi khi chỉ sửa một vài dòng. Vì vậy, delta LOC cần được đọc cùng diff và mục tiêu PR.

### Phạm vi đếm cần nhất quán

Trước khi dùng LOC làm chỉ số xu hướng, cần thống nhất có tính hay loại trừ:

- Mã nguồn do nhóm phát triển duy trì.
- Mã kiểm thử và fixture.
- Comment và tài liệu được lưu cùng mã.
- Mã sinh tự động (generated code).
- Thư viện bên thứ ba, thư mục vendor hoặc dependency được đưa vào kho mã.
- Tệp cấu hình, migration, schema và script build.

Thông thường, nên báo cáo mã sản phẩm và mã kiểm thử riêng để tránh việc tăng test code làm thay đổi cách diễn giải quy mô mã chạy thực tế. Mã sinh tự động và mã vendor thường được tách khỏi số liệu chính nếu nhóm không trực tiếp duy trì chúng. Quy tắc loại trừ phải được ghi rõ; nếu phạm vi thay đổi, cần đánh dấu để không so sánh trực tiếp số liệu trước và sau như cùng một chuỗi.

## 3. Số lớp (Class Count)

**Số lớp** là số lượng đơn vị khai báo kiểu mà công cụ nhận diện trong phạm vi mã được quét. Tùy ngôn ngữ và công cụ, phép đếm có thể bao gồm class, interface, enum, record, struct hoặc các kiểu lồng nhau.

Số lớp giúp quan sát cách mã được chia thành các thành phần. Một module có nhiều lớp nhỏ có thể thể hiện việc tách trách nhiệm rõ ràng. Nhưng nếu có quá nhiều lớp chỉ chuyển tiếp lời gọi, chứa rất ít hành vi hoặc tạo nhiều tầng trừu tượng không cần thiết, việc tìm hiểu hệ thống cũng có thể trở nên khó khăn.

Một lớp có kích thước lớn và nhiều trách nhiệm có thể là dấu hiệu cần xem xét:

- Lớp có đang đảm nhiệm nhiều lý do thay đổi khác nhau không?
- Các phương thức có thuộc cùng một trách nhiệm nghiệp vụ không?
- Lớp có phụ thuộc quá nhiều thành phần bên ngoài không?
- Có nhóm thuộc tính và phương thức nào có thể tách thành một thành phần có ý nghĩa riêng không?
- Lớp có thể được kiểm thử độc lập hay phải khởi tạo quá nhiều thành phần khác?

Số lớp tăng sau một lần tái cấu trúc không nhất thiết là xấu. Ví dụ, tách một lớp lớn thành ba lớp có trách nhiệm rõ ràng có thể làm số lớp tăng nhưng giảm độ phức tạp của từng thành phần. Ngược lại, tạo nhiều lớp chỉ để làm số dòng của mỗi lớp nhỏ đi có thể khiến thiết kế phân mảnh.

Khi đo số lớp, cần thống nhất có tính lớp lồng nhau, lớp ẩn danh, interface, enum và record hay không. Với một số ngôn ngữ, một tệp có thể chứa nhiều kiểu khai báo; với ngôn ngữ khác, quy ước thường là một lớp chính trên mỗi tệp. Không nên so sánh trực tiếp số lớp giữa các ngôn ngữ hoặc codebase có quy ước tổ chức khác nhau.

## 4. Số phương thức (Method Count)

**Số phương thức** là số lượng hàm hoặc phương thức được khai báo trong phạm vi mã. Tùy ngôn ngữ và công cụ, phép đếm có thể bao gồm constructor, getter/setter, phương thức tĩnh, hàm nội bộ, hàm mở rộng hoặc phương thức được sinh tự động.

Chỉ số này cho biết hành vi được chia thành bao nhiêu đơn vị có thể gọi. Nhiều phương thức nhỏ, có tên rõ và mục đích cụ thể có thể giúp mã dễ hiểu và dễ kiểm thử. Nhưng quá nhiều phương thức có thể tạo ra API nội bộ khó điều hướng, các hàm chuyển tiếp không cần thiết hoặc sự phân mảnh trách nhiệm.

Một lớp có nhiều phương thức cần được xem xét thêm:

- Các phương thức có tập trung vào cùng một trách nhiệm không?
- Nhiều phương thức có lặp lại cùng một đoạn logic không?
- Có nhiều phương thức chỉ khác nhau một chút và có thể dùng chung một phần xử lý không?
- Các phương thức có chia sẻ quá nhiều trạng thái nội bộ khiến thứ tự gọi trở nên quan trọng không?
- Phương thức có thể được kiểm thử độc lập với đầu vào và đầu ra rõ ràng không?

Số phương thức không cho biết độ phức tạp của từng phương thức. Một lớp có mười phương thức đơn giản có thể dễ hiểu hơn một lớp có ba phương thức rất dài với nhiều nhánh điều kiện. Do đó, nên xem method count cùng LOC trên mỗi phương thức, cyclomatic complexity, độ sâu lồng nhau và các chỉ số liên quan.

## 5. Kết hợp LOC, số lớp và số phương thức

Ba số liệu cung cấp những góc nhìn khác nhau:

| Chỉ số | Cho biết | Câu hỏi cần đặt ra |
|---|---|---|
| LOC/SLOC | Kích thước văn bản mã trong phạm vi đo | Mã tăng ở đâu? Tăng do chức năng, kiểm thử, format hay mã sinh tự động? |
| Class count | Số thành phần kiểu được khai báo | Trách nhiệm được phân chia ra sao? Có lớp quá lớn hoặc quá phân mảnh không? |
| Method count | Số đơn vị hành vi được khai báo | Hành vi được tổ chức thế nào? Có phương thức quá dài hoặc quá nhiều hàm chuyển tiếp không? |

Từ các số liệu gốc, nhóm có thể tính một số giá trị trung bình để tìm khu vực cần xem xét:

\[
\text{LOC trung bình/lớp} = \frac{\text{SLOC}}{\text{Số lớp}}
\]

\[
\text{Phương thức trung bình/lớp} = \frac{\text{Số phương thức}}{\text{Số lớp}}
\]

\[
\text{LOC trung bình/phương thức} = \frac{\text{SLOC}}{\text{Số phương thức}}
\]

Các tỷ lệ trên chỉ có ý nghĩa khi phạm vi và cách đếm nhất quán. Nếu không có lớp hoặc phương thức trong phạm vi đo, không thể tính tỷ lệ tương ứng. Trung bình cũng có thể che khuất ngoại lệ: một lớp rất lớn và nhiều lớp nhỏ có thể tạo ra một giá trị trung bình trông bình thường. Vì vậy, hãy xem thêm phân bố, trung vị, phân vị cao hoặc danh sách các lớp/phương thức lớn nhất.

### Ví dụ so sánh hai module

Giả sử hai module cùng được đo theo một công cụ và cùng phạm vi mã:

| Chỉ số | Module A | Module B |
|---|---:|---:|
| SLOC | 1.800 | 1.800 |
| Số lớp | 12 | 4 |
| Số phương thức | 68 | 62 |
| SLOC trung bình/lớp | 150 | 450 |
| Phương thức trung bình/lớp | 5,7 | 15,5 |

Hai module có cùng tổng SLOC nhưng cấu trúc phân bố khác nhau. Module B có ít lớp hơn và nhiều phương thức trung bình trên mỗi lớp hơn; đây là lý do để xem các lớp lớn nhất, trách nhiệm và độ phức tạp của chúng. Chỉ từ bảng này chưa thể kết luận Module B có thiết kế kém hơn. Một lớp điều phối có thể hợp lý khi tập trung các hành vi liên quan; Module A cũng có thể chứa quá nhiều lớp nhỏ hoặc các abstraction không cần thiết.

Để kết luận, nhóm cần mở các lớp có giá trị cực đoan, xem mối liên kết giữa phương thức, đánh giá cohesion/coupling, duplication, complexity và kiểm thử. Chỉ số quy mô giúp chọn nơi cần quan sát sâu hơn.

## 6. Ảnh hưởng của quy mô tới khả năng bảo trì

Quy mô có thể tác động tới nhiều hoạt động trong vòng đời phần mềm. Tác động phụ thuộc vào cách tổ chức mã, độ phức tạp nghiệp vụ, chất lượng kiểm thử và mức độ phụ thuộc giữa các thành phần.

### Khả năng đọc và hiểu mã

Khi tệp, lớp hoặc phương thức quá lớn, người đọc phải giữ nhiều thông tin trong trí nhớ để hiểu luồng xử lý. Tên phương thức không còn phản ánh rõ ý định, nhiều trạng thái nội bộ có thể tương tác và các nhánh điều kiện khó theo dõi. Việc chia nhỏ theo trách nhiệm có thể giảm tải nhận thức, miễn là ranh giới mới có ý nghĩa.

### Review và kích thước PR

PR có nhiều dòng thay đổi thường đòi hỏi reviewer đọc nhiều nội dung hơn và khó tập trung vào từng quyết định. Một PR lớn cũng có thể chứa nhiều loại thay đổi, làm tăng nguy cơ bỏ sót vấn đề hoặc khó xác định nguồn gốc lỗi. Tuy nhiên, số dòng thay đổi không phản ánh đầy đủ độ khó: một thay đổi cấu hình nhỏ có thể ảnh hưởng diện rộng, còn một lần sinh mã có thể thêm hàng nghìn dòng mà logic thủ công thay đổi rất ít.

### Kiểm thử và độ phức tạp

Phương thức dài, có nhiều nhánh và trạng thái thường cần nhiều trường hợp kiểm thử hơn. Một lớp lớn với nhiều phụ thuộc cũng khó cô lập khi kiểm thử. LOC, số lớp và số phương thức không đo trực tiếp độ khó kiểm thử, nhưng giúp phát hiện nơi cần xem cyclomatic complexity, branch coverage và cách tách phụ thuộc.

### Thay đổi, xung đột và phạm vi ảnh hưởng

Nhiều người cùng sửa một tệp lớn hoặc một lớp trung tâm có thể tăng khả năng xung đột merge. Một lớp có quá nhiều nơi sử dụng hoặc phụ thuộc có thể khiến thay đổi nhỏ lan tới nhiều thành phần. Khi đó, cần xem coupling, số nơi gọi, đồ thị phụ thuộc và quyền sở hữu mã bên cạnh chỉ số quy mô.

### Nợ kỹ thuật và chi phí dài hạn

Quy mô tăng liên tục mà không có cấu trúc rõ ràng có thể làm chi phí tìm hiểu và sửa đổi tăng theo thời gian. Tuy nhiên, sản phẩm mở rộng tính năng cũng làm mã tăng tự nhiên. Điều cần theo dõi là liệu tốc độ tăng quy mô có đi kèm với trách nhiệm rõ ràng, kiểm thử phù hợp, mức duplication hợp lý và khả năng thay đổi ổn định hay không.

## 7. Sử dụng chỉ số quy mô trong commit, PR và CI

Để các chỉ số hỗ trợ cải tiến liên tục, cần thu thập chúng theo cùng một phạm vi và gắn với revision cụ thể.

### Ở cấp commit và PR

Với mỗi thay đổi, có thể ghi nhận:

- Số dòng thêm, xóa và thay đổi.
- Số tệp nguồn và tệp kiểm thử bị ảnh hưởng.
- Số lớp và phương thức được thêm hoặc xóa, nếu công cụ có thể xác định đáng tin cậy.
- Những lớp/phương thức có kích thước tăng đáng kể.
- Phần mã mới có thay đổi về complexity hoặc duplication hay không.

Delta LOC hữu ích để ước lượng phạm vi đọc review, nhưng không nên đặt giới hạn cứng cho mọi PR. Nếu PR lớn, có thể chia thành các phần có mục tiêu rõ ràng hoặc cung cấp hướng dẫn review. Nếu thay đổi lớn là cần thiết, mô tả PR nên nêu lý do và cách kiểm chứng.

### Ở cấp module và toàn bộ codebase

Theo dõi snapshot theo commit hoặc theo chu kỳ giúp nhận ra xu hướng tăng trưởng. Nên lưu cùng metadata như ngôn ngữ, nhánh, revision, phiên bản công cụ, phạm vi nguồn và quy tắc loại trừ. Khi thay đổi cấu hình đếm, hãy đánh dấu mốc để phân biệt thay đổi thực của mã với thay đổi phương pháp đo.

Một quy trình tham khảo:

```mermaid
flowchart TD
    A[Checkout revision] --> B[Quét phạm vi mã đã thống nhất]
    B --> C[Đếm SLOC, lớp và phương thức]
    C --> D[Gắn metadata và baseline]
    D --> E[So sánh delta và xu hướng]
    E --> F{Có ngoại lệ đáng chú ý?}
    F -- Có --> G[Xem lớp/phương thức lớn và ngữ cảnh thay đổi]
    F -- Không --> H[Lưu snapshot]
    G --> I[Đối chiếu complexity, duplication, coverage và review]
    I --> H
    H --> J[Dashboard và báo cáo chất lượng]
```

### Dùng trong quality gate

Nhóm có thể dùng các chỉ số quy mô như tín hiệu cảnh báo hoặc điều kiện xem xét, ví dụ:

- Thông báo khi một phương thức mới vượt ngưỡng kích thước do dự án xác định.
- Yêu cầu review bổ sung khi PR thay đổi quá nhiều thành phần quan trọng.
- Theo dõi lớp có SLOC hoặc số phương thức tăng liên tục qua nhiều phiên bản.
- Đưa các lớp có kích thước lớn vào danh sách xem xét complexity và khả năng tách trách nhiệm.

Không nên mặc định chặn hợp nhất chỉ vì LOC, số lớp hoặc số phương thức vượt một con số chung. Ngưỡng hợp lý phụ thuộc ngôn ngữ, framework, loại thành phần và đặc điểm nghiệp vụ. Nếu dùng gate, cần đặt ngưỡng dựa trên dữ liệu của codebase, áp dụng trước với mã mới, cho phép ngoại lệ có lý do và đánh giá lại sau một thời gian.

## 8. Kết hợp với các chỉ số chất lượng khác

Chỉ số quy mô có giá trị cao hơn khi được đọc cùng những chỉ số mô tả thuộc tính khác:

| Chỉ số kết hợp | Điều có thể làm rõ |
|---|---|
| Cyclomatic complexity | Một phương thức có nhiều nhánh quyết định dù LOC không lớn |
| Cognitive complexity | Luồng điều khiển có khó theo dõi và hiểu hay không |
| Duplication | Quy mô tăng do lặp lại logic hay do chức năng mới có trách nhiệm riêng |
| Coverage và branch coverage | Phần mã lớn hoặc nhiều nhánh đã được kiểm tra tới đâu |
| Cohesion | Các phương thức và dữ liệu trong lớp có phục vụ cùng một trách nhiệm không |
| Coupling | Lớp hoặc module phụ thuộc vào bao nhiêu thành phần khác |
| Change frequency | Khu vực nào thường xuyên thay đổi và có thể cần tái cấu trúc |

Ví dụ, một lớp 500 SLOC với 20 phương thức có thể cần xem xét, nhưng nếu complexity của từng phương thức thấp, các phương thức có trách nhiệm nhất quán và coverage tốt thì rủi ro có thể khác với lớp 250 SLOC chỉ có ba phương thức rất phức tạp. Tương tự, LOC giảm sau refactor chưa chắc cải thiện thiết kế nếu logic được chuyển sang một lớp phụ thuộc khó kiểm thử.

## 9. Những sai lầm thường gặp khi diễn giải quy mô

| Cách hiểu sai | Vì sao sai | Cách sử dụng phù hợp |
|---|---|---|
| Nhiều LOC luôn là mã xấu | Chức năng nghiệp vụ có thể cần nhiều xử lý hợp lệ | Xem cấu trúc, complexity và giá trị chức năng |
| Ít LOC luôn là thiết kế tốt | Mã quá ngắn có thể khó đọc hoặc che giấu abstraction phức tạp | Đánh giá khả năng hiểu, kiểm thử và bảo trì |
| Nhiều lớp nghĩa là thiết kế tốt | Có thể tạo ra quá nhiều lớp nhỏ hoặc tầng chuyển tiếp | Xem trách nhiệm, cohesion và coupling |
| Nhiều phương thức nghĩa là lớp phức tạp | Phương thức nhỏ, tập trung có thể làm mã dễ hiểu hơn | Xem phân bố kích thước và complexity từng phương thức |
| So sánh LOC giữa các ngôn ngữ là công bằng | Cú pháp và phong cách biểu đạt khác nhau | So sánh trong cùng ngôn ngữ và quy ước đo |
| PR ít dòng luôn ít rủi ro | Một dòng có thể thay đổi quyền truy cập hoặc thuật toán cốt lõi | Xem tác động, phụ thuộc và mức quan trọng của mã |
| LOC giảm chứng minh refactor thành công | Mã có thể bị nén, chuyển chỗ hoặc xóa hành vi cần thiết | Kiểm tra hành vi, test, cấu trúc và lịch sử thay đổi |

Một sai lầm khác là dùng chỉ số quy mô để xếp hạng lập trình viên. Người xử lý một bài toán phức tạp có thể xóa nhiều mã hoặc viết ít mã hơn người triển khai một tính năng mới. Đánh giá hiệu quả công việc cần dựa trên kết quả, chất lượng, độ khó, mức độ rủi ro và bối cảnh hợp tác, không dựa vào số dòng được tạo ra.

## 10. Checklist theo dõi chỉ số quy mô

- [ ] Định nghĩa LOC/SLOC và cách đếm class/method được ghi rõ.
- [ ] Phạm vi mã nguồn, mã kiểm thử, mã sinh tự động và vendor được phân biệt.
- [ ] Số liệu gắn với commit, nhánh, ngôn ngữ, phiên bản công cụ và thời điểm đo.
- [ ] Báo cáo PR có delta dòng thêm/xóa và các thành phần bị ảnh hưởng.
- [ ] Lớp/phương thức lớn được xem cùng complexity, duplication và trách nhiệm.
- [ ] Trung bình được đọc cùng phân bố và các ngoại lệ lớn.
- [ ] Không so sánh trực tiếp các ngôn ngữ hoặc codebase có cách đo khác nhau.
- [ ] Baseline được giữ nhất quán; thay đổi phạm vi hoặc công cụ được ghi nhận.
- [ ] Quality gate dùng ngưỡng dựa trên dữ liệu dự án và có cơ chế xem xét ngoại lệ.
- [ ] Chỉ số quy mô được dùng để định hướng điều tra và cải tiến, không dùng riêng để kết luận chất lượng hay năng suất.

## Kết luận

LOC mô tả kích thước mã nguồn theo một định nghĩa đếm cụ thể; số lớp cho biết mã được chia thành bao nhiêu thành phần kiểu; số phương thức phản ánh số đơn vị hành vi được khai báo. Khi được đo nhất quán theo commit, PR và module, các chỉ số này giúp nhận ra xu hướng tăng trưởng, khu vực có kích thước bất thường và thay đổi có phạm vi lớn. Chúng cần được kết hợp với complexity, duplication, coverage, cohesion, coupling và review để hiểu ảnh hưởng thực tế của quy mô và quyết định cải tiến dựa trên bằng chứng.
