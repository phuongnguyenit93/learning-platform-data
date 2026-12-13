# Phân biệt phép đo theo phương thức, lớp và mô-đun

Độ phức tạp của mã có thể được quan sát ở nhiều cấp. Ở cấp phương thức (method), nhóm quan tâm một hàm có bao nhiêu nhánh, điều kiện lồng nhau và đường đi cần kiểm thử. Ở cấp lớp (class), câu hỏi chuyển sang số lượng trách nhiệm, phương thức, phụ thuộc và mức độ gắn kết của dữ liệu với hành vi. Ở cấp mô-đun (module), cần xem cấu trúc phụ thuộc giữa các thành phần, chiều lan truyền thay đổi, vòng phụ thuộc và khả năng hiểu một phần hệ thống mà không phải nắm toàn bộ phần còn lại.

Ba cấp này bổ sung cho nhau. Một phương thức ngắn vẫn có thể nằm trong lớp quá nhiều trách nhiệm; một lớp đơn giản vẫn có thể thuộc mô-đun phụ thuộc vào hàng chục thành phần khác. Ngược lại, một phương thức có nhiều nhánh có thể được đặt trong một lớp và mô-đun có ranh giới tốt. Vì vậy, không thể dùng một con số complexity duy nhất để kết luận chất lượng toàn bộ mã nguồn.

Trong continuous inspection, việc phân biệt cấp đo giúp nhóm chọn đúng metric, đọc đúng phạm vi và quyết định nơi cần cải thiện. Báo cáo trên commit, pull request (PR) và CI nên chỉ rõ chỉ số đang nói về method, class hay module; cách tổng hợp ra sao; và finding nào thực sự cần hành động.

## 1. Ba cấp độ đo trả lời ba câu hỏi khác nhau

Có thể bắt đầu bằng cách xác định đơn vị mà metric đang mô tả:

- **Method-level:** một phương thức hoặc hàm có khó hiểu, khó kiểm thử và khó thay đổi không?
- **Class-level:** một lớp có quá nhiều hành vi, dữ liệu hoặc phụ thuộc; các phương thức có cùng phục vụ một trách nhiệm không?
- **Module-level:** một nhóm lớp, package hoặc thành phần có ranh giới rõ; phụ thuộc có đơn giản và có hướng không?

| Cấp đo | Đơn vị quan sát | Vấn đề thường được nhận diện | Câu hỏi khi review |
|---|---|---|---|
| Method | Hàm hoặc phương thức | Nhiều nhánh, điều kiện lồng nhau, hàm dài, nhiều tham số | Hàm có thể hiểu và kiểm thử độc lập không? |
| Class | Lớp | Quá nhiều phương thức/trách nhiệm, phụ thuộc cao, cohesion thấp | Các dữ liệu và hành vi trong lớp có thuộc cùng một vai trò không? |
| Module | Package, component hoặc nhóm lớp | Phụ thuộc lan rộng, chu trình, coupling giữa module, ranh giới mờ | Có thể thay đổi hoặc kiểm thử module mà ít ảnh hưởng phần khác không? |

Tên cấp đo không phải lúc nào cũng trùng với cấu trúc thư mục. Một module trong ngôn ngữ có thể là package, namespace, assembly, service hoặc một tập thành phần do nhóm quy ước. Trước khi so sánh metric, cần thống nhất định nghĩa đơn vị trong dự án.

## 2. Method-level complexity: độ phức tạp bên trong một phương thức

Method-level metrics tập trung vào cấu trúc điều khiển và lượng thông tin mà người đọc phải giữ trong đầu khi theo dõi một hàm. Đây là cấp đo gần với vị trí dòng mã và thường phù hợp để gắn finding trực tiếp vào PR.

### 2.1. Cyclomatic complexity

Cyclomatic complexity ước lượng số đường đi độc lập trong luồng điều khiển. Một cách biểu diễn tổng quát theo đồ thị điều khiển là:

\[
M = E - N + 2P
\]

Trong đó E là số cạnh, N là số nút và P là số thành phần liên thông của đồ thị. Với một hàm đơn giản, liên thông, metric thường có thể được ước lượng bằng một cộng với số điểm quyết định mà công cụ nhận diện.

Ví dụ:

~~~typescript
function calculateShipping(weight: number, express: boolean): number {
  if (weight <= 0) {
    throw new Error("Invalid weight");
  }

  if (weight > 20) {
    return express ? 150 : 100;
  }

  if (express) {
    return 60;
  }

  return 30;
}
~~~

Các quyết định gồm điều kiện kiểm tra trọng lượng, nhánh trọng lượng lớn và toán tử điều kiện express. Theo cách đếm đơn giản, complexity của hàm lớn hơn một hàm tuyến tính không có nhánh. Số cụ thể có thể khác theo công cụ và cách nó tính toán tử logic, toán tử ba ngôi, switch hoặc exception.

Cyclomatic complexity giúp đặt câu hỏi về số đường kiểm thử cần xem xét. Nó không cho biết mỗi đường đi có cùng độ khó hay không và không tự xác định đủ bộ test theo nghiệp vụ.

### 2.2. Cognitive complexity

Cognitive complexity ước lượng nỗ lực đọc hiểu luồng mã. Nó thường tính đến các điểm rẽ nhánh và tăng thêm chi phí khi cấu trúc bị lồng sâu. Mục tiêu là phản ánh phần nào độ khó mà người đọc cảm nhận khi phải theo dõi điều kiện và ngữ cảnh.

Ví dụ lồng nhau:

~~~typescript
function canPublish(article: Article, user: User): boolean {
  if (article.isDraft) {
    if (article.hasPassedReview) {
      if (user.isEditor) {
        return true;
      }
    }
  }

  return false;
}
~~~

Có thể dùng guard clause để làm rõ các điều kiện từ chối:

~~~typescript
function canPublish(article: Article, user: User): boolean {
  if (!article.isDraft) return false;
  if (!article.hasPassedReview) return false;
  if (!user.isEditor) return false;

  return true;
}
~~~

Hai phiên bản có thể có cyclomatic complexity tương đương vì số quyết định không đổi, nhưng phiên bản guard clause giảm mức lồng nhau và có thể dễ đọc hơn. Cognitive complexity là metric phụ thuộc thuật toán của công cụ; cần đọc định nghĩa cụ thể trước khi so sánh giữa các analyzer.

### 2.3. Nesting depth

Nesting depth đo độ sâu lồng nhau của các cấu trúc như if, loop, try/catch hoặc block theo định nghĩa của công cụ. Độ sâu lớn có thể khiến người đọc phải giữ nhiều điều kiện đang có hiệu lực.

Nesting depth khác cyclomatic complexity: một hàm có nhiều nhánh tuần tự có thể có cyclomatic complexity tương đối cao nhưng nesting thấp; một hàm có ít quyết định nhưng lồng sâu có thể khó đọc vì các điều kiện phụ thuộc vào nhau.

Có thể giảm nesting bằng:

- Guard clause cho trường hợp từ chối sớm.
- Tách một đoạn xử lý có trách nhiệm rõ thành hàm riêng.
- Đặt tên cho biểu thức điều kiện dài.
- Dùng cấu trúc dữ liệu hoặc bảng quyết định khi phù hợp.
- Giảm số trạng thái có thể thay đổi trong cùng một hàm.

Không nên chỉ chuyển từng block sang hàm mới để hạ số nesting. Nếu hàm mới có tên chung chung hoặc làm luồng xử lý bị phân mảnh, khả năng hiểu tổng thể có thể giảm.

### 2.4. Kích thước và số tham số của phương thức

Một số công cụ theo dõi số dòng mã (LOC), số câu lệnh, số tham số hoặc số biến cục bộ của phương thức. Đây thường là chỉ báo kích thước và mức tải thông tin, không phải phép đo complexity theo nghĩa luồng điều khiển.

Một hàm dài có thể chỉ chứa nhiều bước tuần tự dễ hiểu. Một hàm rất ngắn có thể chứa một biểu thức logic phức tạp. Tương tự, nhiều tham số có thể cho thấy hàm nhận quá nhiều ngữ cảnh, nhưng cũng có thể là hợp đồng hợp lý của một thao tác toán học hoặc chuyển đổi dữ liệu.

Dùng các metric này như tín hiệu để review:

- Hàm dài có nhiều phần việc độc lập không?
- Các tham số có thể được nhóm thành một đối tượng có ý nghĩa không?
- Có tham số nào chỉ được chuyển tiếp qua nhiều lớp mà không cần thiết không?
- Tên biến và hàm có làm rõ vai trò của từng bước không?
- Hàm có dễ tạo test độc lập mà không cần setup quá lớn không?

### 2.5. Ví dụ đọc metric ở cấp method

Giả sử một PR thêm ba phương thức:

| Phương thức | Cyclomatic complexity | Cognitive complexity | LOC | Nhận xét ban đầu |
|---|---:|---:|---:|---|
| normalizeCode | 2 | 1 | 12 | Ít nhánh, kích thước nhỏ |
| validateRequest | 7 | 11 | 38 | Có nhiều điều kiện và một số nesting |
| processSubmission | 18 | 24 | 96 | Nhiều đường đi, cần xem xét trách nhiệm và test |

Bảng này không đủ để tự động quyết định phương thức nào phải refactor. Người review cần mở code, xem nhánh nghiệp vụ, test hiện có và mức độ quan trọng. Tuy nhiên, processSubmission là ứng viên tốt để điều tra vì nhiều metric cùng báo tín hiệu.

## 3. Class-level complexity: trách nhiệm, phụ thuộc và cohesion của lớp

Ở cấp class, trọng tâm không còn chỉ là số nhánh trong từng phương thức. Nhóm cần xem lớp có quá nhiều hành vi, giữ quá nhiều trạng thái hoặc phụ thuộc vào nhiều thành phần khác nhau hay không.

### 3.1. Weighted Methods per Class (WMC)

WMC là tổng trọng số complexity của các phương thức trong một lớp. Nếu dùng cyclomatic complexity làm trọng số, công thức minh họa là:

\[
WMC(C) = \sum_{i=1}^{n} CC(m_i)
\]

Trong đó n là số phương thức được tính và CC(m_i) là cyclomatic complexity của phương thức thứ i.

Một cách đơn giản hơn có thể dùng trọng số bằng 1 cho mỗi phương thức; khi đó WMC gần với số phương thức của lớp. Vì định nghĩa và lựa chọn trọng số có thể khác, báo cáo phải nêu rõ cách tính.

Ví dụ, một lớp có bốn phương thức với complexity lần lượt là 1, 2, 3 và 14:

\[
WMC = 1 + 2 + 3 + 14 = 20
\]

Tổng WMC là 20, nhưng phương thức cuối chiếm phần lớn độ phức tạp. Nếu chỉ nhìn tổng, nhóm có thể bỏ lỡ một điểm nóng cụ thể. Cần xem WMC cùng phân bố metric theo phương thức và số lượng phương thức.

### 3.2. Response for a Class (RFC)

RFC ước lượng tập hợp các phương thức có thể được thực thi khi một đối tượng nhận một lời gọi, thường tính các phương thức của lớp và những phương thức được gọi trực tiếp hoặc theo cách công cụ định nghĩa.

RFC cao có thể cho thấy một lời gọi vào lớp kéo theo nhiều hành vi hoặc tương tác, khiến việc hiểu tác động và kiểm thử phức tạp hơn.

Tuy nhiên, RFC phụ thuộc vào cách analyzer xây dựng call graph, xử lý dispatch động, callback, reflection và lời gọi qua interface. Hai công cụ có thể cho kết quả khác nhau. Cần dùng RFC như một tín hiệu về độ rộng hành vi có thể kích hoạt, không coi đó là số đường thực thi chính xác.

### 3.3. Coupling Between Objects (CBO)

CBO đo số lớp khác mà một lớp có quan hệ phụ thuộc hoặc kết hợp theo quy tắc của công cụ. CBO cao có thể làm thay đổi ở lớp này ảnh hưởng đến nhiều thành phần khác, hoặc làm lớp khó kiểm thử độc lập.

Ví dụ, một lớp OrderManager vừa truy cập database, gọi payment gateway, gửi email, ghi log, đọc cấu hình, kiểm tra quyền và tạo báo cáo. Nó có thể có nhiều dependency và khó dựng fixture cho test.

Có thể giảm coupling bằng cách:

- Tách trách nhiệm theo vai trò nghiệp vụ.
- Dùng interface ở ranh giới cần thay thế hoặc cô lập.
- Đưa orchestration vào một thành phần rõ ràng.
- Tránh để lớp nghiệp vụ phụ thuộc trực tiếp vào chi tiết hạ tầng.
- Không tạo abstraction chỉ để làm giảm số dependency trên báo cáo.

CBO thấp không luôn tốt hơn. Một lớp có thể cần cộng tác với một số thành phần rõ ràng để hoàn thành trách nhiệm. Mục tiêu là dependency có chủ đích và ổn định.

### 3.4. Lack of Cohesion of Methods (LCOM)

LCOM là họ metric nhằm đánh giá mức độ các phương thức trong một lớp cùng sử dụng dữ liệu hoặc phục vụ một trách nhiệm chung. Có nhiều biến thể công thức, nên không có một cách tính duy nhất áp dụng cho mọi công cụ.

Nếu một lớp có nhiều nhóm phương thức thao tác trên các nhóm thuộc tính hoàn toàn khác nhau, lớp có thể đang chứa nhiều trách nhiệm độc lập. Ví dụ, lớp UserManager vừa xử lý hồ sơ người dùng vừa tạo hóa đơn và gửi thông báo có thể có cohesion thấp.

LCOM cao theo định nghĩa của một công cụ là tín hiệu để xem xét ranh giới lớp. Nó không tự động chứng minh lớp thiết kế sai: các phương thức có thể phối hợp trên dữ liệu thông qua dependency, hoặc công cụ không hiểu đầy đủ cách dữ liệu được truy cập.

### 3.5. Số phương thức, thuộc tính và kích thước lớp

Các chỉ báo bổ sung gồm:

- Số phương thức public/private.
- Số thuộc tính hoặc trường dữ liệu.
- Số dependency được inject.
- Số dòng mã trong lớp.
- Số interface mà lớp triển khai.
- Số lớp hoặc module mà lớp tham chiếu.

Một lớp lớn không nhất thiết có vấn đề nếu nó là một mô hình dữ liệu hoặc schema có nhiều trường nhưng ít hành vi. Ngược lại, một lớp nhỏ vẫn có thể có trách nhiệm không liên quan hoặc phụ thuộc vòng.

Cần đọc kích thước cùng cohesion, coupling và trách nhiệm nghiệp vụ.

### 3.6. Ví dụ đọc metric ở cấp class

| Lớp | Số phương thức | WMC | CBO | RFC | Tín hiệu cần xem |
|---|---:|---:|---:|---:|---|
| MoneyFormatter | 4 | 5 | 2 | 7 | Ít phụ thuộc, hành vi tương đối tập trung |
| OrderCoordinator | 12 | 34 | 11 | 29 | Nhiều hành vi và cộng tác; xem trách nhiệm và orchestration |
| UserAndBillingManager | 18 | 22 | 7 | 24 | Kiểm tra cohesion và khả năng lớp đang gộp nhiều vai trò |

Số liệu chỉ có ý nghĩa trong cùng cách đo và bối cảnh tương tự. Không nên xếp hạng các lớp thuộc framework, domain model và adapter hạ tầng bằng một ngưỡng duy nhất.

## 4. Module-level complexity: cấu trúc phụ thuộc của một nhóm thành phần

Ở cấp module, đơn vị phân tích có thể là package, namespace, assembly, thư viện, service hoặc nhóm lớp. Câu hỏi chính là cấu trúc phụ thuộc có làm cho thay đổi lan rộng, tạo chu trình hoặc khiến ranh giới module khó hiểu hay không.

### 4.1. Fan-in và fan-out

**Fan-in** là số thành phần phụ thuộc vào module đang xét. Fan-in cao cho thấy module được nhiều nơi sử dụng; thay đổi interface của nó có thể ảnh hưởng rộng.

**Fan-out** là số thành phần mà module đang phụ thuộc. Fan-out cao có thể khiến module cần nhiều thành phần khác để hoạt động, tăng độ phức tạp khi kiểm thử, triển khai và thay đổi.

Ví dụ:

- Module SharedTypes có fan-in cao vì nhiều module sử dụng các kiểu dữ liệu chung.
- Module Reporting có fan-out cao vì gọi nhiều dịch vụ và đọc nhiều nguồn dữ liệu.
- Một module vừa có fan-in vừa có fan-out cao có thể trở thành điểm trung tâm, nơi thay đổi dễ lan rộng theo nhiều hướng.

Fan-in cao không tự động xấu: thư viện nền tảng ổn định thường được nhiều module sử dụng. Fan-out cao cũng có thể hợp lý với một composition layer chịu trách nhiệm điều phối. Cần xem độ ổn định, tính chất phụ thuộc và trách nhiệm của module.

### 4.2. Afferent và efferent coupling

Trong một số mô hình kiến trúc:

- **Afferent coupling (Ca):** số module bên ngoài phụ thuộc vào module đang xét.
- **Efferent coupling (Ce):** số module bên ngoài mà module đang xét phụ thuộc vào.

Afferent coupling gần với fan-in; efferent coupling gần với fan-out, nhưng cách đếm cụ thể tùy mô hình và công cụ.

Một module có Ca cao cần ổn định vì nhiều thành phần khác dựa vào nó. Một module có Ce cao cần quản lý dependency cẩn thận vì nó chịu ảnh hưởng từ nhiều thành phần bên ngoài.

### 4.3. Instability

Một metric kiến trúc thường gặp là Instability:

\[
I = \frac{Ce}{Ca + Ce}
\]

Trong đó Ca là afferent coupling và Ce là efferent coupling. Giá trị nằm trong khoảng từ 0 đến 1 khi mẫu số khác 0:

- Gần 0: module được nhiều thành phần khác phụ thuộc và ít phụ thuộc ra ngoài.
- Gần 1: module phụ thuộc ra ngoài nhiều hơn và ít thành phần khác phụ thuộc vào nó.

Nếu Ca + Ce bằng 0, module không có quan hệ phụ thuộc được tính trong phạm vi và công thức không xác định; công cụ có thể xử lý riêng trường hợp này.

Instability không phải điểm chất lượng. Một module ứng dụng ở rìa hệ thống có thể có instability cao là hợp lý. Một module chứa abstraction nền tảng có thể có instability thấp vì cần ổn định cho các thành phần sử dụng.

### 4.4. Dependency cycles

Chu trình phụ thuộc xuất hiện khi module A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A. Chu trình khiến các thành phần khó thay đổi hoặc kiểm thử độc lập vì phải hiểu và có thể khởi tạo cả nhóm.

Ví dụ:

~~~mermaid
flowchart LR
    A[Order] --> B[Billing]
    B --> C[Customer]
    C --> A
~~~

Một cách xử lý có thể là xác định interface thuộc về ranh giới phù hợp, chuyển kiểu dùng chung vào một module ổn định hoặc đảo chiều phụ thuộc để các module cấp cao dựa vào abstraction. Không nên tách một module chỉ để xóa đường nối trong sơ đồ nếu ranh giới mới không phản ánh trách nhiệm nghiệp vụ.

### 4.5. Cohesion và ranh giới module

Module có cohesion tốt tập hợp những thành phần cùng phục vụ một mục tiêu hoặc năng lực nghiệp vụ. Nếu module gom các lớp chỉ vì chúng được dùng chung ở một thời điểm nhưng thay đổi vì những lý do khác nhau, ranh giới có thể chưa phù hợp.

Một số câu hỏi khi review:

- Các lớp trong module có cùng phục vụ một capability hoặc bounded context không?
- Module có thể được mô tả bằng một trách nhiệm rõ không?
- Thay đổi một quy tắc có thường xuyên buộc sửa nhiều module khác không?
- Các thành phần có phụ thuộc vào chi tiết nội bộ của nhau không?
- Module có interface công khai nhỏ và ổn định không?

Cohesion ở cấp module thường khó đo tự động hơn dependency count. Cần kết hợp sơ đồ phụ thuộc, lịch sử thay đổi, ownership và hiểu biết domain.

### 4.6. Ví dụ đọc metric ở cấp module

| Module | Fan-in | Fan-out | Chu trình | Diễn giải |
|---|---:|---:|---|---|
| DomainContracts | 18 | 2 | Không | Được nhiều nơi sử dụng; cần giữ interface ổn định |
| Reporting | 3 | 14 | Không | Phụ thuộc nhiều nguồn; xem ranh giới adapter và orchestration |
| CustomerBilling | 7 | 9 | Có | Chu trình cần điều tra vì có thể gây coupling hai chiều |
| Utilities | 22 | 16 | Không | Tên và phạm vi có thể quá rộng; xem module có gom trách nhiệm không |

Các con số là ví dụ minh họa. Fan-in/fan-out phụ thuộc cách công cụ xác định module và loại dependency được tính.

## 5. Không nhầm metric giữa các cấp

Một số metric có tên hoặc cách diễn giải gần nhau nhưng đo những đối tượng khác nhau.

| Metric | Cấp thường dùng | Đo điều gì | Không nên suy ra |
|---|---|---|---|
| Cyclomatic complexity | Method | Đường đi độc lập trong luồng điều khiển | Tổng độ khó của cả lớp hoặc module |
| Cognitive complexity | Method | Nỗ lực đọc hiểu luồng điều khiển | Chất lượng thiết kế kiến trúc |
| Nesting depth | Method/block | Độ sâu cấu trúc lồng nhau | Số lượng dependency của lớp |
| LOC | Method, class, module | Kích thước mã trong phạm vi | Chất lượng hoặc độ khó theo một tỷ lệ cố định |
| WMC | Class | Tổng trọng số complexity của phương thức | Độ khó của từng phương thức riêng lẻ |
| RFC | Class | Phạm vi phương thức có thể được gọi để phản hồi một yêu cầu | Số request thực tế trong runtime |
| CBO | Class | Số lớp có quan hệ coupling | Mức độ coupling giữa các module ở mọi tầng |
| LCOM | Class | Mức gắn kết giữa phương thức và dữ liệu theo biến thể metric | Chứng minh lớp vi phạm một nguyên tắc thiết kế |
| Fan-in / fan-out | Module | Số quan hệ phụ thuộc vào/ra khỏi module | Độ phức tạp điều khiển bên trong hàm |
| Instability | Module | Tỷ lệ coupling ra so với tổng coupling vào và ra | Mức độ ổn định runtime hoặc tỷ lệ lỗi |
| Dependency cycles | Module/package | Chu trình trong đồ thị phụ thuộc | Chất lượng của từng phương thức |

Một metric có thể được tổng hợp lên cấp cao hơn, nhưng cần công bố phép tổng hợp. Ví dụ, tổng cyclomatic complexity của các method trong class có thể là WMC nếu dùng đúng định nghĩa trọng số; nó không phải cyclomatic complexity của toàn lớp theo một định nghĩa phổ quát.

## 6. Vì sao tổng trung bình có thể che giấu điểm nóng?

Khi tổng hợp metric, một giá trị trung bình có thể làm mờ một phương thức hoặc lớp có rủi ro cao.

Giả sử một lớp có complexity của các phương thức là 1, 2, 3 và 18:

\[
WMC = 1 + 2 + 3 + 18 = 24
\]

Giá trị trung bình là 6, nhưng phương thức cuối có complexity 18. Nếu chỉ báo cáo trung bình, nhóm có thể không nhìn thấy điểm nóng cần xem xét.

Nên theo dõi nhiều góc nhìn:

- **Tổng:** quy mô complexity tích lũy trong phạm vi.
- **Trung bình:** mức complexity trung bình trên đơn vị.
- **Trung vị:** giảm ảnh hưởng của một vài giá trị cực lớn.
- **Giá trị lớn nhất:** tìm điểm nóng.
- **Phân vị:** hiểu phần đuôi phân bố, chẳng hạn nhóm 10% method phức tạp nhất.
- **Phân bố theo module:** xác định complexity tập trung ở đâu.
- **Xu hướng:** xem metric tăng hay giảm qua các commit.

Không phải báo cáo nào cũng cần tất cả thống kê. Chọn cách tổng hợp phù hợp với quyết định cần đưa ra và giữ nhất quán giữa các lần đo.

## 7. Đọc các cấp đo cùng nhau để tìm nguyên nhân

Ba cấp đo giúp phân biệt vấn đề cục bộ với vấn đề cấu trúc.

| Tín hiệu quan sát | Khả năng cần điều tra | Hướng xem xét |
|---|---|---|
| Một method có complexity cao, class còn lại tập trung | Một thao tác có quá nhiều nhánh | Chia nhỏ theo trách nhiệm, đặt tên điều kiện, bổ sung test |
| Nhiều method trong một class đều phức tạp | Class có thể đang gộp nhiều use case | Xem xét tách trách nhiệm và cohesion |
| Method đơn giản nhưng CBO của class cao | Lớp phụ thuộc nhiều dịch vụ hoặc adapter | Làm rõ ranh giới, dependency injection và interface |
| Class riêng lẻ ổn nhưng module có fan-out cao | Module phụ thuộc nhiều module khác | Tách adapter, giảm dependency không cần thiết |
| Nhiều module có dependency cycle | Ranh giới kiến trúc bị đan xen | Phân tích hướng phụ thuộc và interface chung |
| WMC cao nhưng max method complexity thấp | Lớp có nhiều phương thức vừa phải | Xem số trách nhiệm và kích thước lớp |
| Một method rất phức tạp nhưng module ổn định | Điểm nóng cục bộ | Refactor có mục tiêu, không cần tái cấu trúc cả module |

Ví dụ, một lớp có 25 phương thức không nhất thiết cần tách nếu chúng cùng quản lý một aggregate và chia sẻ invariant. Nhưng nếu một nửa phương thức xử lý báo cáo, một phần xử lý thanh toán và phần còn lại gửi thông báo, cohesion thấp có thể là tín hiệu lớp đã gom nhiều trách nhiệm.

## 8. Áp dụng phép đo trong commit, PR và CI

Continuous inspection nên thu metric ở nhiều cấp nhưng trình bày đúng phạm vi để developer có thể xử lý trong vòng phản hồi ngắn.

### 8.1. Khi lập trình

IDE hoặc linter có thể cảnh báo method complexity, nesting depth, số tham số và kích thước hàm ngay khi sửa. Phản hồi tại chỗ giúp người viết hiểu nhánh mới có làm hàm khó kiểm thử hơn không.

Các metric class và module có thể cần phân tích rộng hơn, call graph hoặc dependency graph nên thường phù hợp với bước CI.

### 8.2. Trong pull request

PR nên ưu tiên tác động của diff:

- Method mới hoặc method thay đổi có complexity tăng mạnh không?
- Một class có thêm nhiều dependency hoặc trách nhiệm không?
- PR tạo dependency mới giữa hai module hoặc tạo chu trình không?
- Một interface công khai thay đổi có ảnh hưởng nhiều consumer không?
- Test có bao phủ các nhánh mới và ranh giới quan trọng không?

Nếu một method cũ đã có complexity cao nhưng PR chỉ sửa một dòng nhỏ, finding nên chỉ rõ đó là vấn đề tồn tại hay vấn đề mới. Gate theo mã mới giúp tránh buộc mọi PR giải quyết toàn bộ nợ kiến trúc.

### 8.3. Trong CI trên nhánh chính

CI có thể chạy phân tích toàn repository để theo dõi:

- Phân bố method complexity theo module.
- Lớp có WMC, CBO hoặc RFC cao.
- Module có fan-out lớn hoặc dependency cycles.
- Xu hướng LOC và số lượng thành phần.
- Các vùng có complexity cao đồng thời thay đổi thường xuyên hoặc có nhiều bug.

Kết quả nên được lưu theo commit, phiên bản analyzer và cấu hình metric. Khi công cụ thay đổi thuật toán, cần đánh dấu để không so sánh trực tiếp các số liệu không cùng định nghĩa.

### 8.4. Đưa metric vào quality gate

Gate có thể đặt điều kiện ở nhiều cấp:

| Cấp | Điều kiện minh họa | Phản hồi phù hợp |
|---|---|---|
| Method | Method mới không vượt ngưỡng complexity đã hiệu chỉnh | Hiển thị tên method, vị trí, metric và nhánh liên quan |
| Class | Không tăng mạnh WMC/CBO hoặc không thêm dependency ngoài chính sách | Hiển thị lớp và các dependency mới |
| Module | Không tạo dependency cycle mới; fan-out không vượt ngưỡng cần review | Hiển thị đường phụ thuộc và module liên quan |

Các ngưỡng chỉ là ví dụ chính sách, không phải chuẩn phổ quát. Nhóm cần hiệu chỉnh theo ngôn ngữ, analyzer, kiến trúc, độ rủi ro và lịch sử codebase.

Gate không nên chỉ kiểm tra một ngưỡng tổng. Cần xem xét cả finding mới, điểm nóng lớn nhất và sự thay đổi cấu trúc. Một PR có thể giữ nguyên tổng WMC nhưng làm một method tăng từ 5 lên 20 và giảm complexity ở các method khác; tổng không phản ánh đầy đủ rủi ro mới.

## 9. Chọn cách cải thiện phù hợp với cấp đo

Refactor cần xử lý nguyên nhân ở đúng cấp. Cố giảm metric ở cấp method bằng cách chuyển code sang một class hoặc module khác có thể chỉ di chuyển vấn đề.

### 9.1. Khi vấn đề nằm ở method

Có thể cân nhắc:

- Extract Method khi một đoạn có trách nhiệm và tên rõ.
- Guard clause để giảm nesting.
- Thay chuỗi điều kiện dài bằng bảng quyết định hoặc strategy khi domain phù hợp.
- Tách phần kiểm tra dữ liệu khỏi phần thực hiện tác dụng phụ.
- Giảm trạng thái cục bộ và số tham số.
- Viết test cho từng nhánh trước khi thay đổi cấu trúc.

Không nên tạo nhiều hàm một dòng chỉ để giảm complexity của hàm gốc. Các hàm mới cần thể hiện khái niệm có ý nghĩa và làm luồng đọc dễ theo dõi hơn.

### 9.2. Khi vấn đề nằm ở class

Có thể cân nhắc:

- Tách trách nhiệm theo vai trò nghiệp vụ.
- Di chuyển hành vi về lớp sở hữu dữ liệu liên quan.
- Đưa dependency hạ tầng ra adapter.
- Giữ constructor và public API tập trung.
- Thay lớp điều phối quá lớn bằng các collaborator có hợp đồng rõ.
- Kiểm tra lại cohesion sau khi tách.

Không nên chia class chỉ theo số lượng phương thức. Một aggregate có thể cần nhiều thao tác để duy trì invariant chung; tách sai có thể làm mất kiểm soát trạng thái.

### 9.3. Khi vấn đề nằm ở module

Có thể cân nhắc:

- Phá dependency cycle bằng cách điều chỉnh hướng phụ thuộc.
- Đưa interface về phía thành phần sử dụng hoặc một boundary ổn định.
- Tách adapter khỏi domain logic.
- Gom các thành phần thay đổi cùng lý do vào cùng module.
- Giảm import xuyên tầng và dependency không cần thiết.
- Thiết lập API công khai nhỏ, có phiên bản và ownership rõ.

Không nên tách module chỉ để giảm fan-out nếu kết quả tạo ra nhiều module rất nhỏ phụ thuộc lẫn nhau. Số lượng module tăng có thể làm đồ thị kiến trúc phức tạp hơn.

## 10. Ví dụ xuyên suốt: phân tích một chức năng xử lý đơn hàng

Giả sử repository có lớp OrderService với phương thức submitOrder. PR bổ sung kiểm tra tồn kho, tính phí vận chuyển, áp mã giảm giá, gọi thanh toán và gửi thông báo.

### 10.1. Quan sát ở cấp method

Analyzer cho thấy submitOrder có cyclomatic complexity và cognitive complexity tăng. Code có nhiều nhánh cho tồn kho, loại khách hàng, phương thức vận chuyển, mã giảm giá và lỗi thanh toán.

Hành động đầu tiên là xác định các quy tắc nghiệp vụ độc lập và bổ sung test cho từng nhánh quan trọng. Sau đó có thể tách việc tính giá, kiểm tra tồn kho và điều phối thanh toán thành các thao tác có hợp đồng rõ.

### 10.2. Quan sát ở cấp class

OrderService bắt đầu có dependency tới InventoryRepository, PricingService, ShippingProvider, PaymentGateway, EmailClient, AuditLogger và CustomerRepository. CBO tăng và lớp có nhiều lý do thay đổi.

Có thể giữ OrderService làm thành phần điều phối luồng submit, còn logic tính giá, chọn vận chuyển và thông báo được đặt trong các thành phần có trách nhiệm riêng. Việc tách cần giữ transaction boundary và thứ tự nghiệp vụ đúng.

### 10.3. Quan sát ở cấp module

Module Orders phụ thuộc trực tiếp vào Inventory, Billing, Shipping, Messaging và Customer. Nếu Billing cũng import ngược Orders để lấy trạng thái đơn hàng, đồ thị có thể hình thành cycle.

Nhóm cần xác định hợp đồng giữa Orders và Billing. Có thể dùng event hoặc interface thuộc về boundary phù hợp để loại bỏ dependency ngược. Sau thay đổi, chạy dependency analysis để xác nhận cycle đã biến mất và test contract để bảo vệ giao tiếp.

### 10.4. Xác minh sau refactor

Sau khi thay đổi:

- So sánh complexity của method trước và sau.
- Xem WMC, CBO và cohesion của các class liên quan.
- Kiểm tra fan-in, fan-out và dependency cycles của module.
- Chạy test unit, integration và contract.
- So sánh hành vi quan sát được, không chỉ so sánh metric.
- Xem PR có tạo thêm abstraction hoặc module không cần thiết không.

Refactor chỉ có giá trị khi giảm chi phí hiểu và thay đổi mà vẫn giữ hợp đồng nghiệp vụ. Một metric giảm nhưng coupling tăng hoặc test khó hơn không phải cải thiện toàn diện.

## 11. Các giới hạn khi so sánh complexity

Complexity metrics phụ thuộc ngôn ngữ, analyzer, phiên bản và cấu hình.

- **Khác định nghĩa:** hai công cụ có thể đếm toán tử logic, exception hoặc dispatch khác nhau.
- **Khác phạm vi:** một công cụ đo method, công cụ khác gộp lambda hoặc generated code.
- **Khác kiến trúc:** một module điều phối có thể cần nhiều dependency hơn một thư viện thuần.
- **Khác nghiệp vụ:** một quy tắc vốn có nhiều trạng thái không thể luôn làm đơn giản bằng cách chia hàm.
- **Metric không phản ánh mọi yếu tố:** tên gọi, tài liệu, coupling runtime, concurrency và domain knowledge có thể không xuất hiện trong báo cáo.
- **Thay đổi cấu hình:** nâng analyzer hoặc đổi profile có thể làm số liệu thay đổi dù mã không đổi.

Do đó:

1. So sánh cùng metric, cùng công cụ và cùng cấu hình.
2. Ghi phiên bản analyzer và phạm vi đo.
3. Dùng baseline cho repository hiện có.
4. Ưu tiên xu hướng và finding mới thay vì chỉ nhìn điểm tổng.
5. Kết hợp review, test và dữ liệu lỗi thực tế.
6. Không dùng complexity đơn lẻ để xếp hạng năng suất cá nhân.

## 12. Những lỗi thường gặp khi đọc metric theo cấp

| Lỗi diễn giải | Vì sao sai | Cách đọc đúng |
|---|---|---|
| Dùng cyclomatic complexity của một method để kết luận module phức tạp | Metric chỉ đo luồng điều khiển của method | Xem dependency graph, fan-in/out và chu trình ở module |
| Cộng complexity rồi chỉ nhìn tổng | Một điểm nóng có thể bị các method đơn giản che khuất | Xem tổng, phân bố, trung vị và giá trị lớn nhất |
| Coi WMC là complexity của từng method | WMC tổng hợp trọng số các method trong class | Drill down vào method đóng góp lớn |
| Coi CBO cao luôn là thiết kế xấu | Một số lớp điều phối hoặc adapter cần nhiều collaborator | Xem trách nhiệm, độ ổn định và testability |
| Coi LCOM là kết luận tuyệt đối về cohesion | Có nhiều biến thể và giới hạn phân tích | Dùng làm tín hiệu để review trách nhiệm |
| Tách class để giảm số method | Có thể tạo nhiều class nhỏ nhưng phụ thuộc lẫn nhau | Tách theo trách nhiệm và dữ liệu sở hữu |
| Tách module để giảm fan-out | Có thể tạo thêm chu trình và tầng trung gian | Thiết kế lại hướng phụ thuộc và boundary |
| Dùng một ngưỡng cho mọi ngôn ngữ | Metric và cấu trúc code khác nhau | Hiệu chỉnh theo analyzer và kiến trúc |
| Chỉ kiểm tra tổng repository | Vấn đề mới ở module quan trọng có thể bị che | Theo dõi mã mới và cấp đo cụ thể |

## 13. Checklist đo và sử dụng complexity theo cấp

- [ ] Đã xác định rõ method, class và module theo cấu trúc của dự án.
- [ ] Metric method được định nghĩa rõ, gồm cyclomatic, cognitive và nesting nếu có.
- [ ] Phân biệt metric complexity với chỉ báo kích thước như LOC và số tham số.
- [ ] Class-level report nêu cách tính WMC và định nghĩa RFC, CBO, LCOM.
- [ ] Module-level report xác định fan-in, fan-out, coupling và dependency cycles.
- [ ] Không so sánh số liệu giữa công cụ hoặc phiên bản có định nghĩa khác nhau mà không hiệu chỉnh.
- [ ] Báo cáo hiển thị phân bố, giá trị lớn nhất và điểm nóng, không chỉ trung bình.
- [ ] Finding được gắn với đúng method, class hoặc module.
- [ ] PR tập trung vào complexity mới và tác động của diff.
- [ ] CI theo dõi baseline và xu hướng trên toàn repository.
- [ ] Quality gate dùng ngưỡng phù hợp với cấp đo và rủi ro.
- [ ] Refactor xử lý nguyên nhân ở đúng cấp, không chỉ chuyển metric sang nơi khác.
- [ ] Test xác minh hành vi trước và sau refactor.
- [ ] Dependency cycles và thay đổi hướng phụ thuộc được review.
- [ ] Complexity được kết hợp với lịch sử lỗi, tần suất thay đổi và bối cảnh nghiệp vụ.

Phân biệt phép đo theo method, class và module giúp nhóm hiểu complexity đang nằm ở luồng điều khiển cục bộ, trách nhiệm và phụ thuộc của lớp hay cấu trúc kiến trúc giữa các thành phần. Cyclomatic và cognitive complexity hỗ trợ tìm method khó hiểu; WMC, RFC, CBO và LCOM cung cấp tín hiệu về class; fan-in, fan-out, instability và dependency cycles giúp quan sát module. Khi đọc đúng đơn vị, cách tổng hợp và giới hạn của từng metric, nhóm có thể chọn refactor đúng phạm vi, kiểm tra bằng test và theo dõi cải thiện qua commit, PR và CI mà không chạy theo một con số đơn lẻ.

