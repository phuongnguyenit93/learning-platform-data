# Bản đồ thuật ngữ và lộ trình học qua các họ bài toán tiêu biểu

Lập trình khai báo (declarative programming) là cách biểu đạt một kết quả, quan hệ, điều kiện hoặc trạng thái mong muốn để một bộ máy diễn giải và thực thi. Người viết tập trung mô tả **điều cần đúng**; engine quyết định cách tính toán hoặc các bước cần thực hiện để đạt điều đó.

Đây là một họ cách tiếp cận, không phải một ngôn ngữ hay một cú pháp duy nhất. SQL, Java Stream, ngôn ngữ logic, bộ giải ràng buộc, DSL và cấu hình desired state có bề ngoài khác nhau, nhưng cùng đặt trọng tâm vào việc mô tả ý định. Mỗi họ phù hợp với một dạng bài toán và có một cơ chế thực thi riêng.

Bài này xây dựng bản đồ thuật ngữ để nhận diện các họ đó, giải thích cách engine xử lý khai báo, rồi đề xuất lộ trình học từ truy vấn dữ liệu đến suy luận, tối ưu ràng buộc và quản lý trạng thái hệ thống.

## 1. Mô hình tư duy chung

Hãy phân biệt hai câu hỏi:

- **Kết quả hoặc điều kiện nào cần có?** Đây là phần khai báo.
- **Cần thực hiện những bước nào để có kết quả đó?** Đây là phần thủ tục hoặc kế hoạch thực thi.

Ví dụ, yêu cầu “lấy các đơn hàng đã thanh toán có tổng tiền trên một triệu đồng, nhóm theo khách hàng và tính tổng” mô tả kết quả cần nhận. Trong SQL, ta viết điều kiện lọc và phép nhóm; hệ quản trị cơ sở dữ liệu chọn cách đọc chỉ mục, kết hợp bảng và tổng hợp dữ liệu. Ta không cần chỉ định thứ tự từng thao tác vật lý.

Có thể hình dung vòng xử lý tổng quát như sau:

~~~mermaid
flowchart TD
    A["Bài toán và mục tiêu"] --> B["Khai báo: truy vấn, quy tắc, ràng buộc hoặc trạng thái đích"]
    B --> C["Engine diễn giải và kiểm tra"]
    C --> D["Lập kế hoạch, suy luận, giải hoặc đối chiếu trạng thái"]
    D --> E["Kết quả hoặc hành động thực thi"]
    E --> F["Kiểm tra kết quả và tác dụng phụ"]
    F -->|Điều chỉnh khai báo khi cần| B
~~~

Đây là sơ đồ khái niệm, không phải mọi công nghệ đều có đủ các bước theo cùng một thứ tự. SQL thường có bộ phân tích cú pháp, bộ tối ưu và bộ thực thi truy vấn. Bộ giải ràng buộc có thể truyền bá miền giá trị rồi tìm kiếm nghiệm. Bộ điều khiển desired state quan sát hệ thống, so sánh trạng thái thực tế với trạng thái đích và lặp lại việc điều chỉnh.

Điểm quan trọng là **khai báo không làm engine biến mất**. Engine vẫn phải thực hiện công việc; lập trình viên chuyển một phần quyết định về cách thực hiện cho engine.

## 2. Bản đồ thuật ngữ

| Thuật ngữ | Ý nghĩa | Câu hỏi giúp nhận diện |
|---|---|---|
| Khai báo (declaration) | Mô tả kết quả, quan hệ, điều kiện hoặc trạng thái cần đạt | Ta muốn điều gì đúng? |
| Mệnh lệnh/thủ tục (imperative procedure) | Mô tả các bước và thứ tự thực hiện | Ta phải làm từng bước nào? |
| Ngữ nghĩa (semantics) | Quy định ý nghĩa của khai báo và kết quả hợp lệ | Câu khai báo này thực sự có nghĩa gì? |
| DSL (domain-specific language) | Ngôn ngữ được thiết kế cho một miền vấn đề | Cú pháp nào diễn đạt tự nhiên nhất cho miền này? |
| Query (truy vấn) | Mô tả dữ liệu cần lấy hoặc phép biến đổi quan hệ | Tập kết quả nào thỏa điều kiện? |
| Rule (quy tắc) | Mô tả một quan hệ có thể suy ra từ các quan hệ khác | Từ các sự kiện đã biết, điều gì suy ra được? |
| Constraint (ràng buộc) | Điều kiện mà một nghiệm phải thỏa mãn | Những phương án nào được phép? |
| Objective (hàm mục tiêu) | Tiêu chí để xếp hạng hoặc tối ưu các nghiệm hợp lệ | Trong các nghiệm hợp lệ, nghiệm nào tốt nhất? |
| Engine (bộ máy thực thi) | Thành phần diễn giải và xử lý khai báo | Ai thực hiện phần tính toán? |
| Query planner/optimizer | Thành phần chọn kế hoạch truy vấn và tối ưu nó | Có cách nào thực hiện truy vấn ít tốn kém hơn? |
| Solver (bộ giải) | Thành phần tìm giá trị thỏa các ràng buộc | Có nghiệm không, và nghiệm nào phù hợp? |
| Reconciliation loop (vòng đối soát) | Chu trình quan sát, so sánh và đưa trạng thái thực tế về gần trạng thái đích | Hệ thống đã đạt trạng thái mong muốn chưa? |
| Side effect (tác dụng phụ) | Thay đổi bên ngoài giá trị trả về, như ghi dữ liệu hoặc gọi mạng | Khai báo hoặc hàm được gọi có làm thay đổi thế giới bên ngoài không? |
| Idempotence (tính lặp an toàn) | Lặp lại một thao tác với cùng đầu vào không tạo thêm thay đổi ngoài ý muốn | Chạy lại có làm hệ thống sai lệch thêm không? |
| Convergence (hội tụ) | Quá trình lặp tiến tới trạng thái ổn định thỏa mục tiêu | Sau các lần đối soát, hệ thống có tiến gần trạng thái đích không? |

Một DSL không mặc nhiên là khai báo. DSL có thể mô tả truy vấn, quy tắc hoặc cấu hình, nhưng cũng có thể chứa các lệnh tuần tự. Tương tự, một chương trình Java Stream có phong cách khai báo ở phần pipeline nhưng vẫn dùng lambda để gọi mã Java thông thường. Cần xem ngữ nghĩa và cách engine thực thi, không chỉ nhìn cú pháp.

## 3. Sáu họ bài toán tiêu biểu

### 3.1. Truy vấn dữ liệu: SQL và mô hình quan hệ

SQL phù hợp khi dữ liệu được biểu diễn dưới dạng quan hệ (thường là bảng) và bài toán cần lọc, kết hợp, nhóm, tổng hợp hoặc biến đổi các quan hệ đó.

~~~sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000
ORDER BY revenue DESC;
~~~

Truy vấn mô tả tập kết quả cần nhận. Hệ quản trị cơ sở dữ liệu có thể chọn quét bảng, dùng chỉ mục, đổi thứ tự phép kết hợp hoặc chọn thuật toán tổng hợp khác nhau, miễn là giữ đúng ngữ nghĩa truy vấn.

Các khái niệm cần học:

- **Relation**: quan hệ dữ liệu; trong SQL thực tế thường được trình bày dưới dạng bảng.
- **Selection/filter**: giữ các dòng thỏa điều kiện.
- **Projection**: chọn các cột cần thiết.
- **Join**: kết hợp các quan hệ theo điều kiện.
- **Aggregation/grouping**: nhóm dữ liệu và tính tổng, đếm, trung bình hoặc giá trị khác.
- **Query plan**: kế hoạch vật lý mà engine dùng để thực hiện truy vấn.
- **Index**: cấu trúc hỗ trợ tìm dữ liệu, có thể làm thay đổi chi phí thực thi mà không đổi kết quả logic.

Hai lưu ý quan trọng:

1. Thứ tự dòng không được bảo đảm nếu truy vấn không có **ORDER BY**. Không nên dựa vào thứ tự tình cờ mà engine trả về.
2. SQL thực tế có nhiều chi tiết về **NULL**, phép so sánh ba giá trị, kiểu dữ liệu và transaction. Hiểu truy vấn ở mức ý định là bước đầu; hiểu ngữ nghĩa chính xác mới giúp tránh lỗi dữ liệu.

### 3.2. Biến đổi tập dữ liệu trong chương trình: Java Stream

Java Stream biểu đạt một pipeline xử lý dữ liệu: lấy nguồn, áp dụng các phép biến đổi trung gian rồi kết thúc bằng một phép tiêu thụ hoặc tổng hợp.

~~~java
long count = orders.stream()
    .filter(order -> order.isPaid())
    .filter(order -> order.totalAmount() > 1_000_000)
    .count();
~~~

Pipeline nói rõ điều kiện cần giữ và phép tổng hợp cần lấy. Các phép như **filter**, **map** và **flatMap** thường là phép trung gian; chúng được thực hiện khi có thao tác kết thúc như **count**, **collect** hoặc **reduce**.

Các khái niệm cần học:

- **Source**: nguồn tạo stream, chẳng hạn collection hoặc mảng.
- **Intermediate operation**: phép biến đổi tạo pipeline tiếp theo.
- **Terminal operation**: phép kết thúc và kích hoạt xử lý.
- **Lazy evaluation**: trì hoãn thực thi cho đến khi có thao tác kết thúc.
- **Reduction**: gộp nhiều phần tử thành một kết quả.
- **Parallel stream**: cho phép engine xử lý song song khi điều kiện phù hợp.

Java Stream mang tính lai. Cấu trúc pipeline mô tả chuỗi phép biến đổi, nhưng các lambda bên trong vẫn là mã Java và có thể chứa tác dụng phụ. Nên ưu tiên lambda không làm thay đổi trạng thái bên ngoài, tránh ghi log có ý nghĩa nghiệp vụ, sửa biến dùng chung hoặc ghi cơ sở dữ liệu từ các phép trung gian. Với stream song song, cần đặc biệt chú ý tính kết hợp của phép reduction, thứ tự xử lý và trạng thái dùng chung.

SQL và Java Stream có thể biểu đạt một số phép lọc, ánh xạ và tổng hợp giống nhau. Khác biệt là SQL thường để hệ quản trị dữ liệu tối ưu trên quan hệ và lưu trữ; Java Stream thường xử lý dữ liệu đang có trong tiến trình ứng dụng.

### 3.3. Suy luận từ sự kiện và quy tắc: lập trình logic

Lập trình logic mô tả sự kiện (facts), quy tắc (rules) và câu hỏi (queries). Engine tìm xem một kết luận có thể được suy ra từ các sự kiện và quy tắc đã khai báo hay không.

Ví dụ giả mã theo phong cách Datalog:

~~~prolog
parent(mai, an).
parent(an, binh).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).

?- ancestor(mai, Who).
~~~

Hai dòng đầu khai báo sự kiện quan hệ cha/mẹ. Hai quy tắc định nghĩa quan hệ tổ tiên trực tiếp và gián tiếp. Câu hỏi cuối yêu cầu engine tìm các giá trị **Who** thỏa quan hệ. Cú pháp và cách xử lý đệ quy, phủ định có thể khác nhau giữa các hệ logic; đoạn trên minh họa ý tưởng, không phải cam kết cú pháp chạy được trên mọi engine.

Các khái niệm cần học:

- **Fact**: sự kiện được cung cấp.
- **Rule**: quy tắc suy ra quan hệ mới từ các quan hệ đã có.
- **Predicate**: quan hệ được đặt tên và nhận các đối số.
- **Unification**: tìm cách gán biến để các biểu thức hoặc quan hệ khớp nhau.
- **Inference**: quá trình suy ra kết luận.
- **Recursion**: quy tắc có thể tham chiếu đến quan hệ được định nghĩa bởi chính các quy tắc.

Họ này phù hợp với bài toán quan hệ phụ thuộc, phân quyền, đồ thị quan hệ, truy vết nguồn gốc và suy luận từ tập quy tắc. Khi học sâu hơn, cần hiểu miền dữ liệu, cách engine xử lý đệ quy, phủ định và tính đầy đủ của kết quả.

### 3.4. Tìm phương án thỏa điều kiện: constraint programming

Lập trình ràng buộc mô tả biến, miền giá trị và các điều kiện mà lời giải phải thỏa mãn. Engine tìm một hoặc nhiều cách gán giá trị hợp lệ.

Ví dụ bài toán xếp lịch:

- Mỗi ca trực được gán cho một nhân viên.
- Một nhân viên không thể trực hai ca trùng giờ.
- Mỗi ca phải có đủ số người.
- Tổng số ca của mỗi nhân viên không vượt giới hạn.
- Nếu cần tối ưu, ưu tiên lịch phân bổ công bằng hoặc giảm số lần đổi ca.

Ta có thể mô hình hóa bằng các thành phần:

| Thành phần | Ví dụ trong bài toán xếp lịch |
|---|---|
| Biến | Nhân viên được gán cho từng ca |
| Miền giá trị | Danh sách nhân viên đủ điều kiện |
| Ràng buộc cứng | Không trùng lịch; đủ người mỗi ca |
| Ràng buộc mềm | Hạn chế ca đêm liên tiếp |
| Hàm mục tiêu | Giảm độ lệch số ca giữa các nhân viên |

Phân biệt **tìm nghiệm** và **tối ưu nghiệm**. Một mô hình có thể chỉ yêu cầu tìm bất kỳ phương án thỏa mọi ràng buộc cứng. Khi thêm hàm mục tiêu, solver tìm phương án tốt nhất theo tiêu chí đã định, trong giới hạn thuật toán và thời gian cho phép. Nếu không có nghiệm, cần xác định ràng buộc nào xung đột hoặc miền giá trị nào quá hẹp.

Các khái niệm cần học gồm biến, miền giá trị, ràng buộc cứng/mềm, lan truyền ràng buộc (constraint propagation), tìm kiếm (search), tính khả thi (feasibility) và tối ưu hóa (optimization). Họ này phù hợp với lập lịch, phân công, đóng gói, định tuyến và phân bổ tài nguyên.

### 3.5. Ngôn ngữ chuyên biệt: DSL

DSL là ngôn ngữ có cú pháp và khái niệm được thiết kế cho một miền cụ thể. Ví dụ có thể là ngôn ngữ truy vấn, ngôn ngữ mô tả quy tắc giá, ngôn ngữ cấu hình giao diện hoặc ngôn ngữ mô tả hạ tầng.

Một DSL khai báo có thể cho phép người dùng viết:

~~~text
discount when customer.tier == "gold"
  and order.total >= 1000000
  then rate = 0.10
~~~

Đây là ví dụ minh họa, không phải cú pháp của một sản phẩm cụ thể. Ý định là mô tả điều kiện áp dụng giảm giá và mức giảm. Engine của miền bán hàng sẽ diễn giải biểu thức theo quy tắc nghiệp vụ.

DSL giúp thu hẹp phạm vi biểu đạt, làm cho cấu hình gần với ngôn ngữ miền và có thể cho phép người không chuyên lập trình chỉnh sửa quy tắc. Đổi lại, người thiết kế DSL phải xác định cú pháp, kiểu dữ liệu, ngữ nghĩa, thông báo lỗi, phiên bản và cách kiểm thử. Một DSL có thể là khai báo hoặc mệnh lệnh; tên gọi “DSL” chỉ nói về phạm vi ngôn ngữ, không xác định phong cách lập trình.

### 3.6. Khai báo trạng thái đích: desired-state configuration

Trong hệ thống vận hành, người dùng thường mô tả trạng thái mong muốn, chẳng hạn dịch vụ cần có ba bản sao đang chạy và dùng một phiên bản ứng dụng cụ thể.

~~~yaml
service:
  name: billing
  replicas: 3
  image: billing:2.4
~~~

Đoạn cấu hình chỉ minh họa một mô hình desired state. Một bộ điều khiển (controller) có thể quan sát trạng thái thực tế, so sánh với cấu hình đích, tạo hoặc điều chỉnh tài nguyên, rồi quan sát lại. Nếu một bản sao bị dừng, controller có thể tạo bản thay thế để đưa hệ thống về gần trạng thái khai báo.

Vòng đối soát thường có dạng:

1. Đọc trạng thái mong muốn.
2. Quan sát trạng thái thực tế.
3. Tính phần chênh lệch.
4. Thực hiện hành động để thu hẹp chênh lệch.
5. Quan sát lại và lặp tiếp.

Họ này gắn với các khái niệm **controller**, **reconciliation**, **drift** (độ lệch giữa trạng thái thực tế và trạng thái đích), **idempotence** và **convergence**. Vì controller có thể chạy nhiều lần, hành động cần được thiết kế để chạy lặp an toàn. Quá trình cũng phải xử lý lỗi tạm thời, tài nguyên không sẵn sàng và thay đổi ngoài dự kiến.

Desired state đặc biệt hữu ích khi quản lý hạ tầng, triển khai ứng dụng, cấu hình cụm máy và vận hành dịch vụ dài hạn. Nó có tác dụng phụ thật sự vì engine có thể tạo, sửa hoặc xóa tài nguyên bên ngoài.

## 4. So sánh các họ bài toán

| Họ bài toán | Ta khai báo | Engine thường làm gì? | Ví dụ phù hợp | Điều cần cẩn trọng |
|---|---|---|---|---|
| SQL/quan hệ | Tập dòng, cột và điều kiện kết quả | Lập kế hoạch và thực thi truy vấn | Báo cáo doanh thu, lọc và kết hợp dữ liệu | Thứ tự dòng, **NULL**, transaction, chi phí truy vấn |
| Java Stream | Pipeline biến đổi và phép tổng hợp | Đánh giá pipeline khi có thao tác kết thúc | Lọc, ánh xạ và tổng hợp collection | Lambda có tác dụng phụ, stream song song, thứ tự |
| Logic | Sự kiện, quy tắc và câu hỏi | Khớp biến, suy luận và tìm kết luận | Quan hệ tổ tiên, phân quyền, phụ thuộc | Đệ quy, phủ định và ngữ nghĩa engine |
| Constraint | Biến, miền giá trị và điều kiện hợp lệ | Lan truyền ràng buộc và tìm nghiệm | Xếp lịch, phân công, phân bổ | Mô hình thiếu hoặc mâu thuẫn, thời gian tìm kiếm |
| DSL | Biểu thức theo ngôn ngữ của một miền | Phân tích và diễn giải theo ngữ nghĩa DSL | Quy tắc giá, chính sách, truy vấn chuyên biệt | Cú pháp dễ đọc nhưng ngữ nghĩa mơ hồ |
| Desired state | Trạng thái đích của hệ thống | Quan sát, đối chiếu, áp dụng thay đổi và lặp | Triển khai, cấu hình và vận hành hạ tầng | Drift, retry, idempotence, tác dụng phụ |

Không nên xếp các họ này thành một thang “khai báo nhiều hơn” hoặc “tốt hơn”. Chúng giải quyết các dạng vấn đề khác nhau. SQL rất tự nhiên cho truy vấn quan hệ; solver phù hợp khi phải tìm cách gán giá trị thỏa nhiều điều kiện; controller phù hợp khi phải duy trì trạng thái của hệ thống đang thay đổi.

## 5. Engine thực thi khai báo như thế nào?

Engine của từng họ khác nhau, nhưng có thể dùng một số câu hỏi chung để đọc và hiểu chúng:

**Đầu vào được diễn giải ra sao?** Engine phân tích cú pháp, kiểm tra kiểu hoặc kiểm tra cấu trúc khai báo. Một biểu thức hợp cú pháp chưa chắc đã hợp lệ về ngữ nghĩa.

**Engine tạo kế hoạch gì?** Cơ sở dữ liệu tạo query plan; runtime của Stream tổ chức pipeline; engine logic chọn cách suy luận; solver chọn chiến lược lan truyền và tìm kiếm; controller xác định hành động cần thiết để giảm độ lệch trạng thái.

**Engine được tự do tối ưu đến đâu?** Engine có thể đổi thứ tự phép toán nếu kết quả vẫn giữ nguyên ngữ nghĩa. Tuy nhiên, tác dụng phụ, thứ tự quan sát được, tính không xác định hoặc ràng buộc thời gian có thể giới hạn quyền tối ưu.

**Kết quả được xác định như thế nào?** Có hệ thống trả về một tập kết quả, có hệ thống tìm một nghiệm, có hệ thống tối ưu một nghiệm, và có hệ thống liên tục điều chỉnh trạng thái. Không nên mặc định tất cả đều là hàm thuần nhận đầu vào rồi trả về đầu ra.

**Lỗi và tác dụng phụ được quản lý ra sao?** Truy vấn có thể thất bại vì kiểu hoặc quyền truy cập; solver có thể báo không có nghiệm; controller có thể gặp lỗi khi tạo tài nguyên. Cần biết lỗi nào được trả về, lỗi nào được thử lại và trạng thái nào đã thay đổi trước khi lỗi xảy ra.

Một cách học hiệu quả là theo dấu cùng một khai báo qua bốn lớp: cú pháp người dùng viết, ngữ nghĩa của khai báo, kế hoạch engine chọn và kết quả quan sát được. Cách này giúp tránh nhầm lẫn giữa “câu lệnh trông có vẻ khai báo” và “hành vi thực tế của hệ thống”.

## 6. Lộ trình học đề xuất

Lộ trình dưới đây đi từ bài toán có kết quả dễ quan sát đến bài toán có suy luận, tìm kiếm và tác dụng phụ. Có thể học theo thứ tự này hoặc đi thẳng đến họ gần với công việc đang làm.

### Chặng 1: Nhận diện ý định và ngữ nghĩa

Chọn một bài toán nhỏ, viết yêu cầu bằng ngôn ngữ tự nhiên, sau đó phân biệt:

- Đầu vào là dữ liệu, sự kiện, biến hay trạng thái hiện tại?
- Đầu ra là tập kết quả, kết luận, nghiệm hay trạng thái hệ thống?
- Điều kiện nào bắt buộc phải đúng?
- Điều gì được phép thay đổi trong quá trình thực thi?

**Bài tập:** mô tả yêu cầu “tìm khách hàng có ít nhất ba đơn đã thanh toán” mà chưa viết code. Xác định rõ điều kiện, kết quả và các trường hợp biên.

### Chặng 2: Học SQL để hiểu khai báo trên dữ liệu

Thực hành **SELECT**, **WHERE**, **JOIN**, **GROUP BY**, **HAVING**, biểu thức tổng hợp và **ORDER BY**. Sau đó xem query plan để nhận ra sự khác nhau giữa truy vấn logic và cách engine đọc dữ liệu.

**Kết quả cần đạt:** có thể viết truy vấn đúng yêu cầu, giải thích vì sao thứ tự kết quả cần **ORDER BY**, và đọc được kế hoạch thực thi ở mức cơ bản.

### Chặng 3: Học Java Stream để hiểu pipeline

Thực hành **filter**, **map**, **flatMap**, **distinct**, **sorted**, **reduce**, **collect** và các thao tác kết thúc. So sánh pipeline với vòng lặp tương đương. Quan sát khi nào pipeline được thực thi và kiểm tra các lambda có tác dụng phụ hay không.

**Kết quả cần đạt:** biết chọn pipeline dễ đọc, tránh thay đổi trạng thái dùng chung và nhận diện khi nào xử lý song song có thể làm thay đổi thứ tự hoặc hiệu năng.

### Chặng 4: Học logic để hiểu suy luận

Tạo một tập facts nhỏ về người, quan hệ và quyền truy cập. Viết rule suy ra quan hệ bắc cầu, sau đó đặt query để kiểm tra kết luận. Thử thêm dữ liệu và quan sát tập kết quả thay đổi như thế nào.

**Kết quả cần đạt:** phân biệt fact, rule và query; giải thích được một kết luận được suy ra từ những tiền đề nào.

### Chặng 5: Học constraint để hiểu tìm kiếm nghiệm

Mô hình hóa bài toán phân công có ít biến và miền giá trị nhỏ. Bắt đầu với ràng buộc cứng, kiểm tra có nghiệm hay không, rồi thêm hàm mục tiêu hoặc ràng buộc mềm. Cố tình tạo một cặp điều kiện xung đột để quan sát kết quả vô nghiệm.

**Kết quả cần đạt:** chuyển yêu cầu thành biến, miền giá trị, ràng buộc và mục tiêu; phân biệt “không có nghiệm” với “chưa tìm được nghiệm trong giới hạn đã đặt”.

### Chặng 6: Học DSL và desired state để hiểu khai báo trong hệ thống

Đọc một DSL thực tế trong miền quen thuộc. Xác định phần nào là cú pháp, phần nào là ngữ nghĩa và thành phần nào diễn giải nó. Tiếp theo, khai báo một trạng thái đích đơn giản và theo dõi vòng đối soát khi trạng thái thực tế bị thay đổi.

**Kết quả cần đạt:** giải thích được DSL không tự quyết định phong cách lập trình; mô tả được cách controller phát hiện drift và đưa hệ thống về trạng thái đích.

### Chặng 7: Kết nối các họ bằng một bài toán tổng hợp

Dùng một bài toán quản lý đơn hàng làm ví dụ:

1. Dùng SQL để truy vấn đơn đã thanh toán.
2. Dùng Java Stream để biến đổi một tập đơn hàng trong ứng dụng.
3. Dùng rule logic để suy ra khách hàng đủ điều kiện theo các quan hệ nghiệp vụ.
4. Dùng constraint để phân bổ đơn cho kho hoặc nhân viên theo giới hạn năng lực.
5. Dùng DSL để mô tả chính sách ưu tiên.
6. Dùng desired state để khai báo số worker hoặc tài nguyên cần có nhằm xử lý hàng đợi.

Mục tiêu không phải ép mọi phần vào cùng một công nghệ. Hãy chọn cách biểu đạt theo bản chất của từng phần và xác định ranh giới giữa các engine.

## 7. Kiểm thử và đánh giá chương trình khai báo

Kiểm thử khai báo cần kiểm tra cả kết quả lẫn các giả định về cách engine vận hành.

| Cần kiểm tra | Cách kiểm tra |
|---|---|
| Kết quả đúng | Dùng bộ dữ liệu nhỏ có kết quả mong đợi rõ ràng |
| Điều kiện biên | Thử dữ liệu rỗng, giá trị thiếu, giá trị trùng, giới hạn miền và dữ liệu bất thường |
| Ngữ nghĩa | Kiểm tra **NULL**, thứ tự, đệ quy, phủ định hoặc quy tắc ưu tiên theo công nghệ |
| Tính bất biến | Xác nhận các điều kiện luôn phải đúng sau xử lý |
| Tính lặp an toàn | Chạy lại cùng khai báo và kiểm tra có phát sinh thay đổi ngoài ý muốn không |
| Khả năng quan sát | Ghi nhận query plan, kết quả suy luận, trạng thái solver hoặc lịch sử đối soát |
| Tác dụng phụ | Xác định tài nguyên, dữ liệu hoặc dịch vụ nào có thể bị thay đổi |

Với truy vấn và pipeline, nên dùng dữ liệu kiểm thử nhỏ để so sánh kết quả với đáp án đã tính độc lập. Với logic, kiểm tra cả kết luận đúng và kết luận không được phép suy ra. Với constraint, kiểm tra trường hợp có nghiệm, nhiều nghiệm và vô nghiệm. Với desired state, kiểm tra lần chạy đầu, lần chạy lặp lại và tình huống trạng thái thực tế bị lệch.

Khi đánh giá hiệu năng, hãy đo trên dữ liệu và điều kiện gần với thực tế. Một khai báo ngắn chưa chắc chạy nhanh; chi phí còn phụ thuộc vào kích thước dữ liệu, chỉ mục, độ phức tạp suy luận, không gian tìm kiếm, chiến lược song song và số lần đối soát.

## 8. Chọn họ bài toán phù hợp

Hãy bắt đầu từ hình dạng của vấn đề:

- Dữ liệu dạng bảng, cần lọc/kết hợp/tổng hợp: bắt đầu với SQL.
- Một tập phần tử trong ứng dụng, cần lọc/ánh xạ/gộp: cân nhắc Java Stream.
- Có facts và cần suy ra quan hệ hoặc kết luận: cân nhắc lập trình logic.
- Có nhiều cách gán giá trị và phải thỏa nhiều điều kiện: cân nhắc constraint programming.
- Người dùng miền nghiệp vụ cần biểu đạt chính sách bằng cú pháp riêng: cân nhắc thiết kế hoặc dùng DSL.
- Cần duy trì hạ tầng hay dịch vụ ở trạng thái ổn định qua thời gian: cân nhắc desired-state configuration và reconciliation.

Trong thực tế, một hệ thống có thể kết hợp nhiều họ. Chẳng hạn, ứng dụng dùng SQL để lấy dữ liệu, Java Stream để định dạng kết quả, rule engine để áp dụng chính sách và controller để duy trì tài nguyên. Điều cần thiết là xác định rõ dữ liệu và trách nhiệm của từng thành phần, đồng thời tránh để cùng một quy tắc nghiệp vụ bị định nghĩa khác nhau ở nhiều nơi.

## 9. Tự kiểm tra mức độ hiểu

Bạn đã nắm được bản đồ khi có thể tự trả lời những câu hỏi sau:

1. Vì sao SQL có thể mô tả kết quả mà không chỉ định thứ tự đọc bảng?
2. Vì sao Java Stream vừa có phong cách khai báo vừa có thể chứa mã mang tính thủ tục?
3. Fact, rule và query khác nhau như thế nào trong lập trình logic?
4. Ràng buộc cứng khác hàm mục tiêu ra sao?
5. Vì sao DSL không đồng nghĩa với lập trình khai báo?
6. Vì sao controller cần lặp lại việc đối soát desired state?
7. Với mỗi họ, engine được quyền tối ưu điều gì và bị giới hạn bởi điều gì?
8. Những tác dụng phụ nào cần được kiểm thử hoặc quan sát?

Nếu có thể giải thích các câu hỏi này bằng một ví dụ nhỏ của chính mình, bạn đã có nền tảng để học sâu từng công nghệ. Khi chuyển sang một họ mới, hãy luôn tìm hiểu ba điều trước: **ngữ nghĩa của khai báo, cơ chế engine thực thi và cách kiểm chứng kết quả**.
