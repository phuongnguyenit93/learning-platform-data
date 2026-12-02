# Mô hình cây, đồ thị và lựa chọn theo quan hệ thực tế

Một nền tảng học tập có thể tổ chức danh mục **Lập trình → Khoa học máy tính → Thuật toán** như một cây. Nhưng quan hệ giữa các khóa học lại khác: khóa **Thuật toán** có thể yêu cầu cả **Cấu trúc dữ liệu** và **Toán rời rạc**, tức một khóa học có nhiều điều kiện tiên quyết. Nếu ép mọi quan hệ vào cùng một cây, ta có thể phải nhân bản khóa học, làm sai dữ liệu hoặc không biểu diễn được những đường phụ thuộc quan trọng.

**Mô hình dữ liệu** không chỉ quyết định cách lưu thông tin. Nó quyết định những quan hệ nào được biểu diễn trung thực, những bất biến nào phải bảo vệ và những thuật toán nào có thể áp dụng. **Cây (tree)** thích hợp với cấu trúc phân cấp có một đường dẫn duy nhất tới mỗi nút. **Đồ thị (graph)** mô tả rộng hơn các liên kết, phụ thuộc, kết nối và đường đi giữa nhiều đối tượng.

Bài thuộc chương **Mô hình dữ liệu** của **COMPUTER_SCIENCE_FUNDAMENTALS**, xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, đồng thời kết nối các mô hình với chương trình, hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **đỉnh/nút**, **cạnh**, **đường đi**, **chu trình**, **gốc**, **cha–con**, **tổ tiên–hậu duệ**.
2. Phân biệt **cây**, **rừng**, **đồ thị có hướng**, **đồ thị vô hướng** và **đồ thị có hướng không chu trình (DAG)**.
3. Xác định điều kiện để mô hình phân cấp thực sự là cây: một gốc, mỗi nút khác gốc có đúng một cha, không có chu trình và mọi nút thuộc cùng cấu trúc liên thông.
4. Phân biệt **cấu trúc sở hữu/phân cấp** với **liên kết tham chiếu**, **phụ thuộc**, **thành viên** và **quan hệ nhiều–nhiều**.
5. Chọn biểu diễn phù hợp: **parent pointer**, **danh sách kề**, **danh sách cạnh**, **ma trận kề** hoặc bảng quan hệ trong SQL.
6. Áp dụng **DFS**, **BFS**, phát hiện chu trình và sắp xếp topo cho những yêu cầu đúng phạm vi.
7. Phân tích độ phức tạp theo số đỉnh **V**, số cạnh **E** và độ sâu **d**.
8. Thiết kế bất biến dữ liệu, kiểm thử và xử lý cập nhật để tránh tạo cấu trúc sai hoặc quan hệ không hợp lệ.

## 2. Bắt đầu từ quan hệ thực tế, không bắt đầu từ hình vẽ

Trước khi vẽ cây hoặc đồ thị, hãy định nghĩa:

- **Đối tượng là gì?** Khóa học, bài học, người dùng, phòng ban, tài liệu, máy chủ?
- **Định danh đối tượng là gì?** ID bất biến hay tên hiển thị có thể trùng?
- **Quan hệ mang ý nghĩa gì?** “Là con của”, “phải học trước”, “đang liên kết với”, “thuộc nhóm”, “có thể truy cập”?
- **Quan hệ có hướng không?** “A yêu cầu B” khác “B yêu cầu A”; “A là bạn của B” có thể đối xứng theo đặc tả.
- **Một đối tượng có bao nhiêu đối tượng liên kết?** Một cha, nhiều cha, không giới hạn số thành viên?
- **Cho phép chu trình không?** Đường mạng có thể vòng; quan hệ tiên quyết học tập thường không nên vòng.
- **Quan hệ có thay đổi theo thời gian không?** Chuyển phòng ban, đổi khóa học tiên quyết, cập nhật tuyến mạng?
- **Cần thực hiện thao tác gì?** Tìm cha, lấy toàn bộ hậu duệ, tìm đường đi, phát hiện vòng phụ thuộc, trả lời nhiều truy vấn?

Việc chọn cây hay đồ thị phải dựa trên **ngữ nghĩa và những thao tác cần hỗ trợ**, không dựa vào việc dữ liệu “trông giống sơ đồ tổ chức” hay “được hiển thị theo dạng thụt lề”.

### 2.1. Hai câu hỏi phân định rất hữu ích

**Câu hỏi A:** Mỗi phần tử khác gốc có **đúng một phần tử cha theo cùng một quan hệ**, và có thể đi từ một gốc tới mọi phần tử mà không quay vòng không? Nếu có, cây có thể phù hợp.

**Câu hỏi B:** Một phần tử có thể có **nhiều nguồn liên kết**, có kết nối ngang, hoặc có đường vòng không? Nếu có, cần mô hình đồ thị hoặc một **mô hình kết hợp**: cây cho quan hệ phân cấp chính, cạnh tham chiếu cho các quan hệ còn lại.

Không nên “ép” một nút có nhiều cha thành hai nút bản sao chỉ để hình vẽ thành cây nếu nghiệp vụ yêu cầu chúng là **cùng một đối tượng**.

## 3. Đồ thị: mô hình tổng quát của quan hệ

Một đồ thị thường được mô tả là:

\[
G=(V,E),
\]

với:

- \(V\): tập **đỉnh (vertices/nodes)**, biểu diễn các đối tượng.
- \(E\): tập **cạnh (edges)**, biểu diễn các quan hệ giữa các đỉnh.

### 3.1. Đồ thị vô hướng

Cạnh giữa A và B được xem là cặp không thứ tự:

\[
\{A,B\}.
\]

Nếu quan hệ thật sự đối xứng, như “có đường cáp nối trực tiếp giữa hai thiết bị” khi không xét hướng truyền, ta có thể dùng cạnh vô hướng.

~~~mermaid
graph LR
    A["Thiết bị A"] --- B["Thiết bị B"]
    B --- C["Thiết bị C"]
    C --- A
~~~

Đồ thị trên có **chu trình** A–B–C–A. Với kết nối mạng, chu trình có thể tạo ra các tuyến dự phòng. Nó không mặc nhiên là lỗi dữ liệu.

### 3.2. Đồ thị có hướng

Cạnh có hướng là cặp có thứ tự:

\[
(u,v).
\]

Nó biểu thị hướng từ u tới v. Ví dụ, nếu ta quy ước **môn tiên quyết → môn phụ thuộc**, cạnh **A → B** nghĩa là phải học A trước B.

~~~mermaid
flowchart LR
    L["Logic"] --> DS["Cấu trúc dữ liệu"]
    M["Toán rời rạc"] --> AL["Thuật toán"]
    DS --> AL
~~~

A → B **không tự suy ra** B → A. Nếu quan hệ có cả hai chiều, phải biểu diễn theo quy tắc của mô hình.

### 3.3. Đỉnh, cạnh và định danh

Một khóa học có thể đổi tên nhưng vẫn là khóa học cũ. Vì vậy, **ID** thường là định danh ổn định hơn tên hiển thị.

Ví dụ:

~~~text
Course ID = CS-120
Name hiện tại = Cấu trúc dữ liệu
Name trước đây = Các cấu trúc dữ liệu cơ bản
~~~

Nếu quan hệ phụ thuộc được lưu theo **tên**, đổi tên có thể làm hỏng liên kết. Nếu lưu theo **ID**, liên kết có thể giữ nguyên trong khi thuộc tính hiển thị thay đổi.

Cạnh cũng có thể có thuộc tính: loại quan hệ, trọng số, thời điểm hiệu lực, nguồn tạo và trạng thái. Khi đó ta đang sử dụng **đồ thị có thuộc tính (property graph)** hoặc một biểu diễn tương đương trong cơ sở dữ liệu quan hệ.

## 4. Cây: một loại đồ thị có ràng buộc mạnh

### 4.1. Cây vô hướng

Một **cây vô hướng** là đồ thị vô hướng:

1. **Liên thông**: giữa mọi cặp đỉnh có đường đi.
2. **Không có chu trình**.

Hệ quả quan trọng: giữa bất kỳ hai đỉnh của cây có **đúng một đường đi đơn**. Nếu có hai đường đi đơn khác nhau, chúng sẽ tạo ra một chu trình; nếu không có đường đi nào thì đồ thị không liên thông.

Với cây hữu hạn có V đỉnh:

\[
|E|=|V|-1.
\]

Trong một đồ thị vô hướng hữu hạn, điều kiện “liên thông và có V−1 cạnh” tương đương với “là cây”. Tuy nhiên, **chỉ có V−1 cạnh là chưa đủ** nếu đồ thị không liên thông.

### 4.2. Cây có gốc

Khi chọn một đỉnh làm **gốc (root)**, ta tổ chức quan hệ theo chiều **cha → con**. Cây có gốc thường có:

- **Root**: nút không có cha.
- **Parent**: cha trực tiếp.
- **Child**: con trực tiếp.
- **Ancestor**: tổ tiên, có thể cách nhiều cấp.
- **Descendant**: hậu duệ.
- **Leaf**: lá, nút không có con.
- **Depth**: độ sâu, số cạnh từ gốc tới nút.
- **Height**: chiều cao theo quy ước, số cạnh dài nhất từ nút tới một lá ở bên dưới.

Ví dụ:

~~~mermaid
flowchart TD
    R["Nền tảng học tập"] --> C["Khoa học máy tính"]
    R --> D["Khoa học dữ liệu"]
    C --> A["Thuật toán"]
    C --> S["Cấu trúc dữ liệu"]
    D --> P["Phân tích dữ liệu"]
~~~

Ở đây:

- **Nền tảng học tập** là gốc.
- **Khoa học máy tính** là cha của **Thuật toán** và **Cấu trúc dữ liệu**.
- **Thuật toán** là lá, có độ sâu 2 nếu độ sâu gốc là 0.
- Đường từ gốc đến **Thuật toán** là duy nhất.

### 4.3. Một cha nhưng nhiều con

Trong một cây có gốc, **mỗi nút khác gốc có đúng một cha**. Một nút cha có thể có **0, 1 hoặc nhiều con**, trừ khi đặc tả ràng buộc số con.

“Cây nhị phân (binary tree)” là trường hợp đặc biệt mà mỗi nút có **tối đa hai con** và trong mô hình cây nhị phân có thứ tự, hai vị trí **trái/phải** có ý nghĩa. Cây danh mục không mặc nhiên là cây nhị phân.

### 4.4. Cây con và phân cấp

**Cây con (subtree)** gốc tại nút u gồm u và các hậu duệ của u. Phép lấy cây con rất hữu ích để:

- Hiển thị toàn bộ danh mục dưới “Khoa học máy tính”.
- Tính số bài học trong một nhánh.
- Thực hiện một số thao tác kế thừa quyền theo phân cấp, nếu chính sách hệ thống cho phép.
- Xác định một nhánh sẽ bị ảnh hưởng nếu chuyển hoặc xóa nút.

## 5. Rừng, DAG và đồ thị tổng quát khác nhau thế nào?

### 5.1. Rừng (forest)

Một **rừng** là đồ thị vô hướng không có chu trình nhưng **có thể không liên thông**. Mỗi thành phần liên thông của rừng là một cây.

Trong dữ liệu phân cấp, nếu có nhiều gốc như “Chương trình A” và “Chương trình B”, ta có một **rừng các cây có gốc**. Có thể thêm một **gốc ảo** nếu thực sự cần giao diện hiển thị chung, nhưng phải phân biệt gốc ảo với dữ liệu nghiệp vụ thật.

### 5.2. DAG — đồ thị có hướng không chu trình

Một **DAG (directed acyclic graph)** là đồ thị có hướng không có chu trình có hướng.

~~~mermaid
flowchart LR
    A["Toán rời rạc"] --> C["Thuật toán nâng cao"]
    B["Cấu trúc dữ liệu"] --> C
    D["Lập trình cơ bản"] --> B
~~~

**Thuật toán nâng cao** có **hai nút đi vào** từ các môn tiên quyết khác nhau. DAG này **không phải cây có gốc theo quan hệ cha–con**, vì một nút có thể có nhiều nguồn phụ thuộc.

DAG có thể có nhiều đỉnh không có cạnh đi vào và có nhiều đường khác nhau từ một đỉnh tới đỉnh khác. Tính **không chu trình** chưa đủ để biến đồ thị thành cây.

### 5.3. Đồ thị tổng quát

Đồ thị tổng quát cho phép những quan hệ phức tạp hơn:

- **Nhiều liên kết** tới cùng một đối tượng.
- **Chu trình** khi hợp lý.
- **Cạnh hai chiều** hoặc các quan hệ đối xứng.
- **Cạnh có trọng số**.
- **Nhiều loại cạnh**, ví dụ “theo dõi”, “sở hữu”, “phụ thuộc”, “cùng nhóm”.

| Đặc tính | Cây có gốc | Rừng các cây | DAG | Đồ thị tổng quát |
| --- | --- | --- | --- | --- |
| Có chu trình theo cấu trúc chính? | Không | Không | Không có chu trình có hướng | Có thể |
| Một nút có nhiều cha theo cùng quan hệ? | Không | Không | Có thể | Có thể |
| Có đúng một gốc toàn cấu trúc? | Có | Không nhất thiết | Không nhất thiết | Không bắt buộc |
| Đường từ gốc tới mỗi nút có duy nhất? | Có | Có trong mỗi cây từ gốc tương ứng | Không đảm bảo | Không đảm bảo |
| Dùng cho | Danh mục phân cấp chặt | Nhiều danh mục độc lập | Tiên quyết, phụ thuộc | Mạng, liên kết, quan hệ đa dạng |

## 6. Ví dụ xuyên suốt: một nền tảng học tập

Giả sử hệ thống có:

1. Danh mục chủ đề, mỗi danh mục con nằm dưới **một danh mục cha**.
2. Các khóa học, mỗi khóa có thể xuất hiện trong **nhiều lộ trình học**.
3. Điều kiện tiên quyết, một khóa học có thể yêu cầu **nhiều khóa khác**.
4. Học viên tham gia nhiều khóa học, một khóa có nhiều học viên.
5. Bài học có tài liệu và liên kết tham khảo giữa nhiều chủ đề.
6. Những nhóm kiến thức cùng chủ đề nhưng không theo quan hệ phân cấp.

Nếu ép cả sáu loại quan hệ vào một cây, dữ liệu sẽ sai hoặc trở nên rườm rà.

### 6.1. Phân tích theo từng loại quan hệ

| Quan hệ | Ý nghĩa | Mô hình phù hợp | Lý do |
| --- | --- | --- | --- |
| Danh mục cha–con | Một danh mục có một cha theo phân cấp chính | Cây hoặc rừng | Đường phân cấp duy nhất |
| Khóa học thuộc lộ trình | Một khóa có thể nằm trong nhiều lộ trình | Nhiều–nhiều / đồ thị hai phía | Không có một cha duy nhất |
| Môn A tiên quyết của B | A phải trước B, thường không cho vòng | DAG | Một môn có nhiều môn tiên quyết |
| Học viên đăng ký khóa | Nhiều học viên và nhiều khóa | Quan hệ nhiều–nhiều | Cạnh có thuộc tính ngày đăng ký, trạng thái |
| Tài liệu tham khảo tài liệu | Liên kết chéo | Đồ thị có hướng | Có thể có vòng tham chiếu |
| Khóa học gắn thẻ | Nhiều khóa dùng cùng thẻ | Quan hệ nhiều–nhiều | Thẻ là đối tượng dùng lại |

**Một sản phẩm thường cần nhiều mô hình quan hệ song song.** Cây không phải là đối thủ của đồ thị; về mặt toán học, cây chính là một loại đồ thị, còn trong thiết kế phần mềm ta có thể dùng cây cho một quan hệ và đồ thị tổng quát cho các quan hệ khác.

## 7. Khi nào chọn cây?

Cây là lựa chọn tốt khi dữ liệu có **phân cấp sở hữu hoặc phân cấp chứa đựng rõ ràng**:

- Mỗi nút con có đúng một cha theo quan hệ chính.
- Không có chu trình “A thuộc B, B lại thuộc A”.
- Muốn hiển thị breadcrumb từ gốc tới nút.
- Thường xuyên cần truy vấn tổ tiên, hậu duệ, độ sâu và cây con.
- Một nhánh có thể di chuyển như một đơn vị nếu quy tắc nghiệp vụ cho phép.

### 7.1. Ví dụ mô hình danh mục

~~~text
Nền tảng
├── Phát triển phần mềm
│   ├── Khoa học máy tính
│   └── Web
└── Dữ liệu
    ├── Phân tích dữ liệu
    └── Học máy
~~~

Nếu **Khoa học máy tính** chỉ có một cha là **Phát triển phần mềm**, cấu trúc này phù hợp với cây.

Nhưng nếu bài **Độ phức tạp thuật toán** cần xuất hiện ở cả danh mục **Khoa học máy tính** và **Tối ưu hóa**, không nên tạo hai bản sao nội dung khác ID mà không có lý do nghiệp vụ. Một cách thiết kế là:

- **Cây danh mục** giữ phân cấp điều hướng.
- **Bảng liên kết bài học–danh mục** cho phép cùng một bài gắn nhiều danh mục.

### 7.2. Cảnh báo từ hệ thống tệp

Cây thư mục là hình dung trực quan rất hữu ích. Tuy nhiên, các hệ thống tệp thực tế có thể hỗ trợ **symbolic link, hard link, mount point** hoặc các loại tham chiếu khác. Khi tính cả những liên kết ấy, mô hình đường dẫn có thể tạo ra đồ thị hoặc những quan hệ tham chiếu không còn là cây thuần túy.

Vì vậy, câu “hệ thống tệp là cây” thường mô tả **cấu trúc điều hướng thư mục cơ bản**, không khẳng định mọi tham chiếu và đối tượng của mọi hệ thống tệp đều thỏa bất biến cây.

## 8. Khi nào cần đồ thị thay vì cây?

Hãy cân nhắc đồ thị khi:

1. **Một nút có thể có nhiều cha hoặc nhiều nguồn phụ thuộc.**
2. **Có liên kết ngang** giữa các nhánh.
3. **Cho phép chu trình** và chu trình mang ý nghĩa nghiệp vụ.
4. Cần tìm **đường đi**, số bước ngắn nhất, kết nối, thành phần liên thông hoặc ảnh hưởng lan truyền.
5. Cạnh có **trọng số, loại quan hệ, trạng thái hoặc thời gian hiệu lực**.
6. Cần quản lý nhiều loại đối tượng và nhiều kiểu liên kết.

### 8.1. Môn tiên quyết là DAG, không phải cây

~~~mermaid
flowchart LR
    P["Lập trình cơ bản"] --> S["Cấu trúc dữ liệu"]
    M["Toán rời rạc"] --> A["Thuật toán"]
    S --> A
    A --> O["Tối ưu hóa"]
    M --> O
~~~

Theo quy ước **môn tiên quyết → môn cần học sau**, môn **Tối ưu hóa** có thể phụ thuộc vào cả **Thuật toán** và **Toán rời rạc**. Không thể buộc mỗi môn chỉ có một cạnh đi vào mà vẫn giữ nguyên thông tin.

Nếu tạo vòng:

~~~text
A tiên quyết của B
B tiên quyết của C
C tiên quyết của A
~~~

thì không có thứ tự học nào thỏa tất cả điều kiện. **Chu trình** là lỗi đối với quy tắc tiên quyết nghiêm ngặt, dù chu trình có thể hợp lệ trong đồ thị mạng hoặc liên kết tài liệu.

### 8.2. Đồ thị không phải lúc nào cũng cần cơ sở dữ liệu đồ thị

Mô hình logic có thể là đồ thị nhưng lưu trong:

- Bảng **nodes** và **edges** của SQL.
- Danh sách kề trong bộ nhớ.
- Tệp chứa các cạnh.
- Một hệ quản trị cơ sở dữ liệu đồ thị chuyên dụng.

**Mô hình quan hệ và công nghệ lưu trữ là hai lựa chọn khác nhau.** Cần đánh giá thao tác truy vấn và quy mô trước khi quyết định công nghệ.

## 9. Phân biệt quan hệ, hướng và bậc của quan hệ

### 9.1. Hướng không phải là chi tiết trang trí

Quan hệ:

~~~text
Khóa A -> Khóa B
~~~

phải có ý nghĩa được quy định rõ. Trong bài này, với quan hệ tiên quyết, cạnh **A → B** nghĩa là **A phải học trước B**.

Nếu đổi quy ước cạnh thành “B lưu danh sách các môn tiên quyết”, dữ liệu và thuật toán vẫn có thể đúng, nhưng **code sắp xếp topo phải dùng nhất quán hướng**. Đảo một cạnh có thể đảo thứ tự khuyến nghị hoặc làm sai kiểm tra phụ thuộc.

### 9.2. Một–một, một–nhiều, nhiều–nhiều

| Tính chất | Ví dụ | Mô hình thường gặp |
| --- | --- | --- |
| Một–một | Một tài khoản có một hồ sơ chính trong một đặc tả cụ thể | Khóa duy nhất hoặc quan hệ 1–1 |
| Một–nhiều | Một danh mục cha có nhiều danh mục con | Parent ID trên nút con |
| Nhiều–nhiều | Học viên đăng ký nhiều khóa; khóa có nhiều học viên | Bảng nối hoặc cạnh đồ thị |
| Nhiều loại liên kết | Một tài liệu có thể “tham chiếu” và “thay thế” tài liệu khác | Cạnh có type và thuộc tính |

“Bậc của quan hệ” ở bảng này là **cardinality trong mô hình dữ liệu**, cần phân biệt với **degree của đỉnh trong lý thuyết đồ thị**, tức số cạnh nối với một đỉnh theo quy ước.

### 9.3. Cạnh có nhiều thuộc tính

Một quan hệ đăng ký không chỉ là “học viên nối với khóa học”:

~~~text
enrollment:
    student_id
    course_id
    enrolled_at
    status
    progress
~~~

Nếu nghiệp vụ cho phép đăng ký lại nhiều lần, một cặp student_id–course_id có thể xuất hiện ở **nhiều đợt học**. Khi đó khóa định danh cạnh phải bổ sung đợt/ID đăng ký, không đặt ràng buộc duy nhất trên cặp khóa học–học viên một cách máy móc.

## 10. Biểu diễn cây bằng parent pointer

Một cách đơn giản là lưu mỗi nút cùng ID cha:

~~~text
id       parent_id    name
root     NULL         Nền tảng
dev      root         Phát triển
cs       dev          Khoa học máy tính
web      dev          Web
data     root         Dữ liệu
~~~

Mỗi hàng có **tối đa một parent_id**, nên cấu trúc vật lý dễ phù hợp với quy tắc một cha.

### 10.1. Ví dụ Python xây danh sách con

~~~python
parent_of = {
    "root": None,
    "dev": "root",
    "cs": "dev",
    "web": "dev",
    "data": "root",
}

children_of = {node: [] for node in parent_of}
for node, parent in parent_of.items():
    if parent is not None:
        children_of[parent].append(node)

print(children_of["dev"])  # ['cs', 'web']
~~~

Ở đây cấu trúc dữ liệu **parent_of** lưu hướng con → cha, còn **children_of** lưu cha → danh sách con. Hai dạng biểu diễn phục vụ những thao tác khác nhau:

- Tìm cha trực tiếp bằng parent_of: O(1) trung bình với hash map.
- Liệt kê con trực tiếp bằng children_of: O(số con), sau khi đã xây chỉ mục.
- Tìm toàn bộ hậu duệ: duyệt các nút trong cây con.

### 10.2. Parent ID chưa tự bảo đảm là cây hợp lệ

Một bảng parent_id vẫn có thể chứa:

- Cha không tồn tại, nếu thiếu ràng buộc tham chiếu.
- Nút tự làm cha của chính nó.
- Chu trình A → B → C → A.
- Nhiều nút không cha, tạo rừng hoặc dữ liệu không hợp lệ tùy yêu cầu.
- Nút bị tách khỏi cây chính.

Vì vậy **dạng cột parent_id không phải một bằng chứng** rằng dữ liệu thỏa mọi bất biến của cây.

## 11. Kiểm tra một mô hình cha–con có thực sự là cây

Giả sử mỗi nút là một khóa trong dictionary và giá trị là cha hoặc None. Ta muốn xác định:

1. Mọi cha khác None phải tồn tại.
2. Có **đúng một gốc**.
3. Không có chu trình.
4. Mọi nút tới được từ gốc khi đi theo cạnh cha → con.

### 11.1. Mã kiểm tra trong Python

~~~python
def validate_rooted_tree(parent_of):
    if not parent_of:
        return False, "Khong co nut"

    nodes = set(parent_of)
    roots = [u for u, p in parent_of.items() if p is None]

    if len(roots) != 1:
        return False, "Can dung mot goc"

    for u, p in parent_of.items():
        if p is not None and p not in nodes:
            return False, f"Cha {p} cua {u} khong ton tai"
        if p == u:
            return False, f"Nut {u} tu lam cha"

    children = {u: [] for u in nodes}
    for u, p in parent_of.items():
        if p is not None:
            children[p].append(u)

    root = roots[0]
    visited = set()
    stack = [root]

    while stack:
        u = stack.pop()
        if u in visited:
            return False, "Chu trinh hoac lien ket lap"
        visited.add(u)
        stack.extend(children[u])

    if visited != nodes:
        return False, "Co nut khong toi duoc tu goc"

    return True, "Cay hop le"


print(validate_rooted_tree({
    "root": None,
    "A": "root",
    "B": "A",
}))
# (True, 'Cay hop le')

print(validate_rooted_tree({
    "root": None,
    "A": "B",
    "B": "A",
}))
# (False, 'Co nut khong toi duoc tu goc')
~~~

Với cấu trúc đúng quy tắc **mỗi nút có tối đa một cha**, chu trình tách rời gốc sẽ làm ít nhất một nút không tới được; hàm phát hiện trường hợp đó qua kiểm tra visited.

### 11.2. Độ phức tạp

Với V nút và V−1 liên kết cha–con ở cây hợp lệ, xây danh sách con và duyệt tốn **O(V)** thời gian, **O(V)** bộ nhớ phụ cho children, visited và stack.

Với dữ liệu lớn, không nhất thiết phải tạo toàn bộ bản sao cấu trúc nếu có chỉ mục và cơ chế kiểm tra khác. Nhưng cần giữ **bất biến nghiệp vụ**, không chỉ tối ưu tốc độ.

### 11.3. Cây có thể là rừng theo đặc tả

Nếu sản phẩm cho phép nhiều chương trình đào tạo độc lập, mỗi chương trình có một gốc, đừng áp đặt **đúng một root** cho toàn bộ kho dữ liệu. Có thể kiểm tra **mỗi thành phần là một cây** và chấp nhận một **rừng**. Bài toán phải quyết định ràng buộc này trước khi viết validation.

## 12. Danh sách kề, danh sách cạnh và ma trận kề

### 12.1. Danh sách kề (adjacency list)

Lưu mỗi đỉnh cùng các đỉnh đi tới trực tiếp:

~~~python
graph = {
    "Logic": ["DataStructures"],
    "Programming": ["DataStructures"],
    "DataStructures": ["Algorithms"],
    "DiscreteMath": ["Algorithms"],
    "Algorithms": [],
}
~~~

Ví dụ này dùng cạnh **khóa tiên quyết → khóa phụ thuộc**. Danh sách kề thường dùng bộ nhớ **O(V+E)** và phù hợp với đồ thị thưa. Duyệt toàn bộ láng giềng của u có chi phí tỷ lệ với số cạnh đi ra từ u.

### 12.2. Danh sách cạnh (edge list)

~~~text
Logic -> DataStructures
Programming -> DataStructures
DataStructures -> Algorithms
DiscreteMath -> Algorithms
~~~

Danh sách cạnh tiện cho import/export, lưu dữ liệu quan hệ, xử lý theo lô hoặc truyền qua mạng. Nhưng muốn tìm nhanh **mọi cạnh đi ra từ một đỉnh**, ta thường cần thêm chỉ mục hoặc chuyển sang danh sách kề.

### 12.3. Ma trận kề (adjacency matrix)

Với V đỉnh đánh chỉ số 0 tới V−1, ma trận \(M\) có:

\[
M[i][j]=
\begin{cases}
1,& \text{có cạnh từ i tới j},\\
0,& \text{không có cạnh}.
\end{cases}
\]

Ma trận kề dùng **O(V²)** bộ nhớ. Truy vấn “có cạnh i → j không?” có thể O(1), nhưng duyệt mọi hàng xóm của một đỉnh thường phải quét V ô, tốn O(V).

### 12.4. So sánh

| Biểu diễn | Bộ nhớ điển hình | Tra cứu cạnh u → v | Duyệt các láng giềng của u | Khi hữu ích |
| --- | --- | --- | --- | --- |
| Danh sách kề dùng list | O(V+E) | O(bậc ra của u) | O(bậc ra của u) | Đồ thị thưa, BFS/DFS |
| Danh sách kề dùng set | O(V+E) trung bình | O(1) trung bình | O(bậc ra của u) | Nhiều truy vấn tồn tại cạnh |
| Danh sách cạnh không chỉ mục | O(V+E) | O(E) trường hợp xấu | O(E) để lọc | Import/export, duyệt cạnh tuần tự |
| Ma trận kề | O(V²) | O(1) | O(V) | Đồ thị dày, nhiều truy vấn cạnh |

Bảng mô tả mô hình phổ biến. Trong ứng dụng thật, chi phí cấp phát đối tượng, hash, định dạng dữ liệu và bộ nhớ máy có thể thay đổi mức sử dụng thực tế.

## 13. Duyệt cây và đồ thị: DFS và BFS

### 13.1. Depth-first search — DFS

**DFS (duyệt theo chiều sâu)** đi sâu theo một nhánh trước rồi quay lại nhánh chưa thăm. Nó phù hợp cho:

- Duyệt cây con và cấu trúc lồng nhau.
- Khám phá thành phần liên thông.
- Một số cách kiểm tra chu trình.
- Xây dựng thứ tự topo hoặc xử lý đệ quy trên đồ thị có hướng, khi có bất biến phù hợp.

DFS có thể dùng **đệ quy** hoặc **stack tường minh**.

### 13.2. Breadth-first search — BFS

**BFS (duyệt theo chiều rộng)** khám phá theo các tầng khoảng cách số cạnh:

- Các nút cách gốc 1 cạnh.
- Sau đó cách 2 cạnh.
- Tiếp tục cho đến hết phần có thể tới.

Trong **đồ thị không trọng số**, BFS tìm đường đi có **ít cạnh nhất**. Nếu cạnh có trọng số khác nhau, “ít cạnh nhất” không nhất thiết là “chi phí nhỏ nhất”.

### 13.3. Mã Python BFS tìm đường đi

~~~python
from collections import deque

def shortest_path_unweighted(graph, start, goal):
    # graph: node -> list các node đi tới.
    if start == goal:
        return [start]

    queue = deque([start])
    parent = {start: None}

    while queue:
        u = queue.popleft()

        for v in graph.get(u, []):
            if v in parent:
                continue

            parent[v] = u

            if v == goal:
                path = []
                cur = goal
                while cur is not None:
                    path.append(cur)
                    cur = parent[cur]
                return list(reversed(path))

            queue.append(v)

    return None


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D", "E"],
    "D": [],
    "E": ["F"],
    "F": [],
}

print(shortest_path_unweighted(graph, "A", "D"))
# ['A', 'B', 'D']

print(shortest_path_unweighted(graph, "D", "A"))
# None
~~~

Lưu ý:

- **Đồ thị có hướng**: A tới D không suy ra D tới A.
- **parent** dùng để khôi phục đường đi.
- Bắt đầu từ start và đánh dấu khi khám phá, tránh đưa một đỉnh vào hàng đợi nhiều lần.

Ví dụ giả định start và goal là những định danh hợp lệ thuộc đồ thị; ứng dụng thật cần kiểm tra đầu vào nếu hợp đồng yêu cầu.

### 13.4. Mã Python DFS bằng stack

~~~python
def dfs_reachable(graph, start):
    stack = [start]
    visited = set()

    while stack:
        u = stack.pop()
        if u in visited:
            continue

        visited.add(u)
        for v in graph.get(u, []):
            if v not in visited:
                stack.append(v)

    return visited


print(dfs_reachable(graph, "A"))
# {'A', 'B', 'C', 'D', 'E', 'F'} theo nghĩa tập phần tử.
~~~

**Không nên dùng thứ tự hiển thị của set để kết luận thứ tự duyệt DFS**, vì set không mô tả thứ tự tham quan cố định trong ví dụ trên.

### 13.5. Vì sao cần visited?

Nếu đồ thị có chu trình A → B → C → A và thuật toán liên tục thêm hàng xóm mà **không ghi nhớ các đỉnh đã xử lý**, nó có thể lặp vô hạn hoặc xử lý rất nhiều lần.

Trên một **cây có gốc** được duyệt đúng chiều cha → con, mỗi nút chỉ có một cha nên không cần visited để chống vòng nếu dữ liệu thật sự thỏa bất biến. Nhưng với dữ liệu nhập từ bên ngoài hoặc đồ thị tổng quát, visited là cơ chế quan trọng để tránh lặp.

### 13.6. Độ phức tạp

Với danh sách kề, DFS/BFS duyệt toàn bộ phần tới được có thời gian **O(V+E)** và bộ nhớ bổ sung **O(V)** cho tập visited, stack/queue hoặc parent. Với cây có V nút, E=V−1, nên thời gian trở thành O(V).

Nếu dùng ma trận kề và phải quét V ô để tìm hàng xóm của mỗi đỉnh, chi phí có thể O(V²).

## 14. Tìm tổ tiên, hậu duệ, đường đi và độ sâu

Trên cây có gốc, nhiều truy vấn đơn giản hơn đồ thị tổng quát.

### 14.1. Tìm tổ tiên của một nút

Nếu có parent_of:

~~~python
def ancestors(parent_of, node):
    if node not in parent_of:
        raise KeyError(node)

    result = []
    current = parent_of[node]

    while current is not None:
        result.append(current)
        current = parent_of[current]

    return result


parent_of = {
    "root": None,
    "dev": "root",
    "cs": "dev",
    "algo": "cs",
}

print(ancestors(parent_of, "algo"))
# ['cs', 'dev', 'root']
~~~

Thời gian O(h) với h là độ sâu của nút; bộ nhớ đầu ra O(h). **Điều kiện:** dữ liệu cha–con phải hợp lệ, không có chu trình và không có cha thiếu. Nếu không, có thể lặp vô hạn hoặc gây lỗi truy cập.

### 14.2. Tìm hậu duệ

Một nút có thể có nhiều con, nên tìm toàn bộ hậu duệ thường cần DFS/BFS trên **children_of**. Chi phí tỷ lệ với kích thước cây con được thăm, nếu danh sách con đã được lập chỉ mục.

### 14.3. Đường đi duy nhất trong cây

Trong cây, giữa hai nút có đúng một đường đi đơn. Có thể tìm **tổ tiên chung gần nhất (lowest common ancestor, LCA)** rồi ghép hai đoạn đường.

Với truy vấn ít, có thể đi ngược cha của từng nút. Với rất nhiều truy vấn LCA trên cây tĩnh, có những kỹ thuật tiền xử lý như **binary lifting** giúp trả lời nhanh hơn, đổi lại dùng thêm bộ nhớ và chi phí chuẩn bị.

Không cần triển khai cấu trúc phức tạp nếu hệ thống chỉ có vài trăm nút và rất ít truy vấn.

## 15. Phát hiện chu trình: khi nào chu trình là lỗi?

Chu trình có ý nghĩa khác nhau tùy quan hệ:

| Quan hệ | Chu trình có thể hợp lệ? | Vì sao |
| --- | --- | --- |
| Danh mục cha–con | Không | Nút sẽ là tổ tiên của chính nó |
| Môn tiên quyết nghiêm ngặt | Không | Không thể sắp thứ tự học thỏa mọi phụ thuộc |
| Phụ thuộc khi build các mô-đun | Thường không | Không có thứ tự topo hợp lệ |
| Liên kết giữa các trang tài liệu | Có | Hai trang có thể tham chiếu lẫn nhau |
| Kết nối mạng | Có | Có thể hỗ trợ đường đi dự phòng |
| Quan hệ theo dõi người dùng | Có | Hai người có thể theo dõi lẫn nhau |

**Không nên áp dụng quy tắc “cấm mọi chu trình” cho mọi loại đồ thị.** Đó là quyết định nghiệp vụ.

### 15.1. Cẩn thận với hướng cạnh

Với **đồ thị có hướng**, chu trình là chuỗi cạnh có hướng quay lại điểm xuất phát, ví dụ A → B → C → A. Hai đỉnh được nối bằng cạnh A → B không tự tạo chu trình nếu không có đường B quay về A.

Với **đồ thị vô hướng**, khi duyệt, cạnh đi ngược về cha vừa đến thường không được tính là một chu trình riêng. Thuật toán phát hiện chu trình vô hướng phải xử lý thông tin nút cha cho phù hợp.

## 16. DAG và sắp xếp topo

Nếu một đồ thị phụ thuộc là **DAG**, ta có thể tìm một **thứ tự topo (topological order)** sao cho với mọi cạnh u → v, u xuất hiện trước v.

Ví dụ:

~~~text
Lập trình cơ bản -> Cấu trúc dữ liệu -> Thuật toán
Toán rời rạc -------------------------> Thuật toán
~~~

Một thứ tự hợp lệ là:

~~~text
Lập trình cơ bản, Toán rời rạc, Cấu trúc dữ liệu, Thuật toán
~~~

Một thứ tự khác cũng có thể đúng:

~~~text
Toán rời rạc, Lập trình cơ bản, Cấu trúc dữ liệu, Thuật toán
~~~

Đây là **thứ tự từng phần**: dữ liệu không bắt buộc phải xác định một thứ tự duy nhất giữa các môn độc lập.

### 16.1. Thuật toán Kahn

1. Tính **bậc vào (in-degree)** của mỗi đỉnh.
2. Đưa các đỉnh có bậc vào 0 vào hàng đợi.
3. Lấy một đỉnh, ghi vào kết quả và “loại” các cạnh đi ra của nó bằng cách giảm bậc vào đỉnh đích.
4. Nếu bậc vào của đỉnh đích về 0, đưa đỉnh ấy vào hàng đợi.
5. Nếu đã ghi hết V đỉnh, có thứ tự topo. Nếu vẫn còn đỉnh chưa xử lý, tồn tại chu trình có hướng.

~~~python
from collections import deque

def topo_sort(graph):
    # Quy ước: prerequisite -> các môn phụ thuộc trực tiếp.
    nodes = set(graph)
    for outgoing in graph.values():
        nodes.update(outgoing)

    indegree = {u: 0 for u in nodes}
    for u, outgoing in graph.items():
        for v in outgoing:
            indegree[v] += 1

    queue = deque(u for u in nodes if indegree[u] == 0)
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in graph.get(u, []):
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)

    if len(order) != len(nodes):
        raise ValueError("Do thi phu thuoc co chu trinh")

    return order


prerequisites = {
    "Programming": ["DataStructures"],
    "DiscreteMath": ["Algorithms"],
    "DataStructures": ["Algorithms"],
    "Algorithms": [],
}

order = topo_sort(prerequisites)
print(order)  # Thứ tự cụ thể có thể khác, nhưng mọi cạnh đều đúng hướng.
~~~

**Điểm cần nhớ:** Vì code dùng **set** để tập hợp đỉnh, thứ tự hàng đợi ban đầu có thể khác giữa các lần chạy hoặc môi trường. Đó không phải lỗi logic vì có thể có nhiều topo order. Nếu sản phẩm cần kết quả **tất định**, hãy dùng cơ chế ưu tiên ổn định, ví dụ min-heap theo ID và định nghĩa quy tắc phá hòa.

### 16.2. Độ phức tạp

Với danh sách kề và hàng đợi deque, Kahn có thời gian **O(V+E)**, bộ nhớ **O(V)** ngoài cấu trúc đồ thị đã lưu. Nếu thêm min-heap để ưu tiên đỉnh theo khóa, độ phức tạp có thể thêm yếu tố log V do thao tác heap.

### 16.3. Thứ tự topo không tự chọn khóa học phù hợp

Topo chỉ bảo đảm **đúng thứ tự ràng buộc phụ thuộc**. Nó không tự tối ưu lịch học theo:

- Thời gian của học viên.
- Khối lượng kiến thức mỗi khóa.
- Số lượng lớp đang mở.
- Khả năng đăng ký.
- Mục tiêu học tập.

Những yêu cầu này có thể cần thuật toán tối ưu, ràng buộc thời gian hoặc mô hình dữ liệu phong phú hơn.

## 17. Lưu cây trong cơ sở dữ liệu quan hệ

Một schema đơn giản dùng **adjacency list model**: mỗi dòng lưu khóa ngoại tới cha.

~~~sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    parent_id BIGINT NULL REFERENCES categories(category_id),
    CHECK (parent_id IS NULL OR parent_id <> category_id)
);
~~~

Bảng này diễn tả quan hệ cha–con. Ràng buộc:

- **PRIMARY KEY** giúp ID duy nhất.
- **FOREIGN KEY** giúp parent_id (nếu có) trỏ đến ID tồn tại, khi DB thực thi ràng buộc khóa ngoại.
- **CHECK** cấm nút tự làm cha trực tiếp.

Nhưng schema **chưa tự cấm chu trình dài** như A → B → C → A và chưa tự bảo đảm chỉ có một gốc. Để bảo vệ cây hợp lệ khi cập nhật, cần kiểm tra tại tầng phù hợp trong **giao dịch**, hoặc dùng cơ chế ràng buộc được hệ quản trị hỗ trợ.

### 17.1. Truy vấn hậu duệ bằng CTE đệ quy

Ví dụ dùng cú pháp SQL thường gặp ở các hệ quản trị hỗ trợ **WITH RECURSIVE**:

~~~sql
WITH RECURSIVE subtree(category_id, name, depth) AS (
    SELECT category_id, name, 0
    FROM categories
    WHERE category_id = :root_id

    UNION ALL

    SELECT child.category_id, child.name, parent.depth + 1
    FROM categories AS child
    JOIN subtree AS parent
        ON child.parent_id = parent.category_id
)
SELECT category_id, name, depth
FROM subtree
ORDER BY depth, category_id;
~~~

Ý nghĩa:

1. Bắt đầu từ category_id được yêu cầu.
2. Lấy các con có parent_id trùng với ID cha đã tìm.
3. Lặp xuống các mức sau.
4. Trả toàn bộ cây con cùng độ sâu tương đối.

**Điều kiện an toàn:** Dữ liệu phải không có chu trình theo quan hệ cha–con, hoặc truy vấn phải có cơ chế chống lặp/giới hạn độ sâu thích hợp. Nếu dữ liệu bị lỗi chu trình, một CTE dùng UNION ALL có thể sinh đệ quy không mong muốn hoặc bị giới hạn bởi hệ quản trị.

### 17.2. Xóa và chuyển nhánh

Nếu xóa một danh mục cha, phải xác định:

- Xóa cả cây con?
- Chuyển các con lên cha của danh mục bị xóa?
- Từ chối xóa nếu còn con?
- Giữ bài học nhưng bỏ liên kết danh mục?

Không có một lựa chọn đúng cho mọi sản phẩm. **ON DELETE CASCADE** có thể tiện nhưng cũng có thể xóa nhiều dữ liệu ngoài ý muốn nếu đặt sai ngữ nghĩa.

Khi **chuyển một nút** sang cha mới, cần kiểm tra cha mới **không nằm trong chính cây con của nút đang chuyển**, nếu không sẽ tạo chu trình. Kiểm tra và cập nhật phải được thiết kế để tránh tranh chấp đồng thời làm hỏng bất biến.

## 18. Những cách lưu cây khác: khi nào nên dùng?

### 18.1. Parent pointer / adjacency list

Mỗi nút lưu parent_id.

**Ưu điểm:** Đơn giản, cập nhật một cạnh cha dễ biểu diễn, phù hợp nhiều ứng dụng.

**Nhược điểm:** Truy vấn hậu duệ nhiều tầng thường cần CTE đệ quy hoặc nhiều lượt truy vấn nếu không có hỗ trợ phù hợp.

### 18.2. Materialized path

Lưu đường đi từ gốc đến nút, ví dụ:

~~~text
/root/dev/cs/algo
~~~

**Ưu điểm:** Một số truy vấn theo tiền tố đường dẫn có thể thuận tiện với chỉ mục và quy tắc mã hóa phù hợp.

**Nhược điểm:** Chuyển cả nhánh có thể cần cập nhật đường dẫn của nhiều nút; phải xử lý phân tách, ký tự đặc biệt và tránh tiền tố nhầm lẫn (ví dụ /a/ với /ab/).

### 18.3. Closure table

Lưu các cặp **tổ tiên–hậu duệ** cùng độ sâu:

~~~text
ancestor_id   descendant_id   distance
root          dev             1
root          cs              2
dev           cs              1
cs            cs              0
~~~

**Ưu điểm:** Truy vấn tổ tiên/hậu duệ có thể nhanh khi có chỉ mục phù hợp.

**Nhược điểm:** Số dòng bổ sung có thể lớn; cập nhật, chuyển nhánh và duy trì tính đúng phức tạp hơn.

### 18.4. Nested sets

Gán khoảng chỉ số trái/phải khi duyệt cây để các nút trong cây con nằm trong một khoảng.

**Ưu điểm:** Có những truy vấn cây con theo khoảng hiệu quả trên cây tương đối tĩnh.

**Nhược điểm:** Chèn hoặc chuyển nhánh có thể gây cập nhật nhiều chỉ số.

**Không nên chọn cách lưu cây chỉ vì nghe tên kỹ thuật.** Hãy đánh giá **tỷ lệ đọc/ghi, số lượng nút, truy vấn cần tối ưu, quy mô nhánh và khả năng cập nhật đồng thời**.

## 19. Lưu quan hệ đồ thị trong SQL

Giả sử có bảng khóa học:

~~~sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL
);
~~~

Ta lưu cạnh phụ thuộc bằng bảng nối:

~~~sql
CREATE TABLE course_prerequisites (
    prerequisite_id BIGINT NOT NULL REFERENCES courses(course_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    PRIMARY KEY (prerequisite_id, course_id),
    CHECK (prerequisite_id <> course_id)
);
~~~

Theo quy ước cạnh:

~~~text
prerequisite_id -> course_id
~~~

Bảng này cho phép:

- Một môn là tiên quyết của nhiều môn.
- Một môn có nhiều môn tiên quyết.
- Không tạo hai cạnh **cùng cặp ID**.
- Không tạo chu trình tự nối dài 1 (self-loop).

Nhưng **PRIMARY KEY và CHECK không ngăn chu trình có từ hai đỉnh trở lên**. Phải kiểm tra khi thêm hoặc thay đổi cạnh nếu quy tắc học thuật yêu cầu DAG.

### 19.1. Kiểm tra vòng phụ thuộc khi thêm cạnh

Muốn thêm cạnh u → v vào DAG hiện có:

> Nếu trong đồ thị hiện tại đã có đường đi **v → … → u**, thêm u → v sẽ tạo chu trình.

Vì vậy, trước khi thêm cạnh, cần kiểm tra **u có tới được từ v không**. Nếu có, từ chối. Với cạnh u=v, chu trình là trực tiếp.

Kiểm tra có thể dùng DFS/BFS với độ phức tạp O(V+E) trong trường hợp xấu. Nếu nhiều thao tác cập nhật, có thể có cấu trúc nâng cao, cache hoặc cách kiểm tra theo lô để giảm chi phí.

**Vấn đề đồng thời:** Nếu hai giao dịch thêm hai cạnh khác nhau đồng thời, mỗi giao dịch có thể kiểm tra trên một ảnh chụp dữ liệu chưa thấy thay đổi của giao dịch kia. Do đó quy trình kiểm tra–ghi cần cơ chế cô lập hoặc đồng bộ đủ mạnh để bảo vệ bất biến, không chỉ kiểm tra ở frontend.

### 19.2. Đồ thị có nhiều loại cạnh

Một bảng tổng quát có thể là:

~~~text
relations:
    relation_id
    source_id
    target_id
    relation_type
    created_at
    valid_from
    valid_to
~~~

Thiết kế này hữu ích khi nhiều loại đối tượng và quan hệ dùng chung cơ sở hạ tầng, nhưng cần đặc tả ràng buộc theo **relation_type**: cạnh “tiên quyết” có thể cấm chu trình, trong khi cạnh “tham khảo” cho phép chu trình.

Nếu mọi quan hệ được đổ chung thành một loại cạnh mà không có ngữ nghĩa, rất khó phân biệt thao tác **lấy hậu duệ** với thao tác **tìm các tài liệu liên quan**.

## 20. Danh mục, thẻ và sự trùng lặp có chủ đích

Một bài học có thể gắn với:

- Một vị trí chính trong cây danh mục.
- Nhiều thẻ chủ đề.
- Nhiều lộ trình học.
- Nhiều khuyến nghị “học sau”, “học cùng”, “tham khảo thêm”.

Ví dụ:

~~~text
Lesson ID: L-075
Title: Độ phức tạp thuật toán
Primary category: Khoa học máy tính / Phân tích chi phí
Tags: thuật toán, tối ưu, Big-O
Learning paths: Nhập môn CS, Phát triển backend
~~~

Một kiến trúc có thể giữ:

- **Cây danh mục** cho breadcrumb và điều hướng chính.
- **Bảng lesson_tags** cho gắn nhiều thẻ.
- **Bảng path_lessons** cho nhiều lộ trình.
- **Bảng lesson_relations** cho liên kết tham khảo hoặc phụ thuộc.

Tránh tạo nhiều bản ghi bài học có nội dung như nhau chỉ vì xuất hiện ở nhiều nơi. Nếu nghiệp vụ thật sự cần **phiên bản riêng** cho từng lộ trình, phải cấp ID và mô hình version riêng một cách có chủ đích.

## 21. Khi quan hệ thay đổi theo thời gian

Một sơ đồ tổ chức hôm nay có thể là cây, nhưng hôm sau nhân viên chuyển phòng ban. Nếu hệ thống lưu **lịch sử**, cùng một nhân viên có thể có nhiều quan hệ “thuộc phòng ban” ở các giai đoạn khác nhau.

Nếu chỉ xét **một thời điểm hiệu lực**, quan hệ có thể là cây. Nếu gộp tất cả bản ghi lịch sử mà không xét thời gian, một người có vẻ có nhiều cha.

### 21.1. Quan hệ có thời gian hiệu lực

Một bản ghi có thể gồm:

~~~text
employee_id
department_id
valid_from
valid_to
~~~

Quy tắc có thể là: **tại mỗi thời điểm, một nhân viên thuộc đúng một phòng ban chính**. Nhưng qua các thời điểm khác nhau, có thể thuộc nhiều phòng ban khác nhau.

Vì vậy, trước khi xác định “một hay nhiều cha”, cần làm rõ **đang mô hình hóa ảnh chụp hiện tại hay toàn bộ lịch sử**.

### 21.2. Quan hệ ma trận tổ chức

Một nhân viên có thể báo cáo cho **quản lý trực tiếp** và phối hợp với **quản lý dự án**. Nếu hai quan hệ không cùng nghĩa, đừng xem đó là “hai cha trái luật” của cùng một cây:

- Quan hệ **line_manager** có thể tạo một cây hoặc rừng quản lý.
- Quan hệ **project_assignment** có thể tạo đồ thị nhiều–nhiều.
- Quan hệ **approver** có thể là một cạnh khác có điều kiện thời gian.

Tách đúng loại quan hệ thường làm mô hình rõ ràng hơn việc buộc mọi thứ vào một sơ đồ phân cấp duy nhất.

## 22. Độ phức tạp và quy mô truy vấn

### 22.1. So sánh theo V và E

| Nhiệm vụ | Mô hình/biểu diễn | Chi phí thường gặp |
| --- | --- | --- |
| Lấy cha trực tiếp của nút | Parent ID có tra cứu theo khóa | O(1) trung bình trong hash map; SQL còn phụ thuộc chỉ mục/I/O |
| Liệt kê con trực tiếp | children_of đã lập chỉ mục | O(số con) |
| Lấy toàn bộ cây con | DFS/BFS trên danh sách con | O(số nút của cây con) |
| Duyệt toàn đồ thị | DFS/BFS trên danh sách kề | O(V+E) |
| Kiểm tra có đường đi u → v | DFS/BFS | O(V+E) trường hợp xấu |
| Sắp xếp topo của DAG | Kahn với deque | O(V+E) |
| Tra cứu cạnh bất kỳ | Ma trận kề | O(1), nhưng tốn O(V²) bộ nhớ |
| Duyệt hàng xóm | Ma trận kề | O(V) trên mỗi đỉnh |
| Duyệt hàng xóm | Danh sách kề | O(số cạnh đi ra) |

Với **cây** có V đỉnh, E=V−1, nên duyệt toàn bộ O(V). Với **đồ thị dày**, E có thể là Θ(V²), nên duyệt toàn bộ có thể Θ(V²).

### 22.2. Độ sâu và ngăn xếp

Trong cây rất sâu, DFS đệ quy có thể cần O(d) khung lời gọi, với d là độ sâu lớn nhất. Nếu d lớn, môi trường chạy có thể chạm giới hạn đệ quy hoặc stack.

Dùng **stack tường minh** giúp kiểm soát việc duyệt nhưng không xóa giới hạn bộ nhớ tổng. Với cây rất rộng, **BFS** có thể cần hàng đợi chứa số lượng lớn các nút ở một tầng. Vì vậy việc chọn DFS hay BFS còn phụ thuộc **hình dạng dữ liệu** và mục tiêu truy vấn.

### 22.3. Chỉ mục và workload

Một biểu diễn hợp lý cho hàng trăm nút có thể không tối ưu cho hàng trăm triệu cạnh. Cần cân nhắc:

- Truy vấn phổ biến: cha trực tiếp, hậu duệ, đường đi, láng giềng, liên thông?
- Tỷ lệ đọc/ghi và tần suất thay đổi cạnh.
- Số bước nhảy quan hệ thường phải truy vấn.
- Dữ liệu có thể lưu trong RAM hay phải đọc từ đĩa?
- Cần truy vấn qua mạng hay thực hiện gần nơi lưu dữ liệu?
- Có cần một kết quả chính xác tại cùng một **snapshot** khi dữ liệu thay đổi không?

Không có lý do phải chọn cơ sở dữ liệu đồ thị cho mọi quan hệ nhiều–nhiều, cũng không có lý do buộc mọi đường đi dài vào những truy vấn SQL đơn giản nếu workload phù hợp với cơ chế duyệt đồ thị chuyên dụng.

## 23. Phân quyền và an toàn dữ liệu

Việc chọn mô hình có ảnh hưởng trực tiếp tới **kiểm soát truy cập**.

### 23.1. Phân quyền theo cây

Một hệ thống có thể định nghĩa:

> Người dùng có quyền xem danh mục cha thì được xem những danh mục con, trừ khi có một quy tắc ghi đè được đặc tả.

Quy tắc này có thể tận dụng quan hệ tổ tiên–hậu duệ trong cây. Nhưng “quyền được kế thừa” **không phải tính chất toán học tự động của cây**; đó là **chính sách ứng dụng**.

### 23.2. Liên kết chéo có thể làm thay đổi đường truy cập

Nếu một bài học gắn với hai danh mục, hoặc một tài liệu có link đến một tài liệu khác, hệ thống phải phân biệt:

- **Được nhìn thấy liên kết**.
- **Được đọc nội dung đích**.
- **Được chỉnh sửa nội dung đích**.

Không nên suy ra người dùng có quyền với tài liệu B chỉ vì họ có thể thấy liên kết A → B. Nếu quan hệ nội bộ lộ ra dữ liệu nhạy cảm, API phải kiểm tra quyền tại **đối tượng đích**, không chỉ tại đường điều hướng.

### 23.3. Giới hạn tài nguyên khi duyệt đồ thị

Dữ liệu không tin cậy có thể tạo nhiều cạnh, chu trình hoặc độ sâu lớn. Một API truy vấn quan hệ nên cân nhắc:

- Giới hạn độ sâu duyệt.
- Giới hạn số nút/cạnh trả về.
- Phân trang hoặc streaming.
- Timeout.
- Bảo vệ chống truy vấn nhiều bước gây tải quá cao.
- Cách trả trạng thái khi kết quả bị giới hạn: **đầy đủ** hay **một phần**.

Đây là nơi mô hình đồ thị liên kết với giới hạn CPU, RAM, cơ sở dữ liệu và băng thông mạng.

## 24. Quy trình chọn mô hình dữ liệu

~~~mermaid
flowchart TD
    A["Định nghĩa đối tượng và loại quan hệ"] --> B{"Mỗi nút có đúng một cha theo quan hệ chính?"}
    B -->|Có| C{"Không chu trình và có gốc rõ ràng?"}
    C -->|Có| T["Cây hoặc rừng"]
    C -->|Không| G["Đồ thị hoặc sửa bất biến"]
    B -->|Không| D{"Quan hệ có hướng và cấm chu trình?"}
    D -->|Có| DAG["DAG"]
    D -->|Không| G2["Đồ thị tổng quát"]
    T --> Q["Chọn biểu diễn và truy vấn"]
    DAG --> Q
    G --> Q
    G2 --> Q
    Q --> R["Ràng buộc dữ liệu, giao dịch và kiểm thử"]
~~~

### 24.1. Bộ câu hỏi ra quyết định

1. **Quan hệ nào là quan hệ chính?** Cha–con hay phụ thuộc/đường đi?
2. **Một đối tượng có thể xuất hiện ở nhiều nhánh nhưng vẫn là một đối tượng không?**
3. **Các cạnh có hướng hay vô hướng?**
4. **Chu trình có ý nghĩa hợp lệ hay là lỗi?**
5. **Cần tìm cha, hậu duệ, đường đi, thứ tự hay tập kết nối?**
6. **Cạnh có thuộc tính và thời gian hiệu lực không?**
7. **Định danh đối tượng có bền vững khi đổi tên không?**
8. **Những bất biến nào cần bảo vệ ở cấp DB/giao dịch?**
9. **Số nút, số cạnh, độ sâu và tần suất truy vấn là bao nhiêu?**
10. **Dữ liệu thay đổi đồng thời không; có cần snapshot nhất quán không?**

**Đáp án thường là mô hình lai**: dùng cây cho phân cấp chính, thêm bảng liên kết hoặc các quan hệ đồ thị cho những kết nối khác.

## 25. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Dữ liệu có phân cấp nghĩa là chỉ cần cây” | Có thể có nhiều quan hệ phụ và liên kết chéo | Phân loại từng loại quan hệ |
| “DAG là cây” | Một đỉnh DAG có thể có nhiều cha và nhiều đường đi | Kiểm tra tính một-cha và duy nhất đường |
| “Có V−1 cạnh là cây” | Đồ thị có thể không liên thông | Cần thêm điều kiện liên thông, không chu trình |
| “Parent ID bảo đảm không chu trình” | FK không tự cấm A → B → C → A | Kiểm tra bất biến khi thêm/chuyển |
| “Một nút xuất hiện ở hai danh mục nghĩa là tạo hai bản sao” | Có thể làm mất định danh và gây lệch dữ liệu | Lưu một đối tượng và nhiều liên kết |
| “Cạnh A → B giống B → A” | Quan hệ có hướng không đối xứng | Quy định rõ ý nghĩa hướng |
| “Mọi chu trình đều sai” | Đồ thị mạng và tham chiếu có thể có chu trình hợp lệ | Cấm chu trình theo **loại quan hệ** |
| “DFS/BFS luôn tìm đường đi ít chi phí nhất” | BFS tối ưu số cạnh, không phải trọng số tùy ý | Chọn thuật toán theo trọng số |
| “Không cần visited vì dữ liệu gần giống cây” | Dữ liệu sai hoặc link chéo có thể gây vòng | Kiểm tra đầu vào, dùng visited khi thích hợp |
| “SQL không lưu được đồ thị” | Bảng cạnh biểu diễn đồ thị hợp lệ | Chọn storage theo truy vấn và quy mô |
| “Đồ thị có nhiều cạnh nên luôn cần graph DB” | Quy mô và workload có thể phù hợp SQL | Đo truy vấn thực tế |
| “Thứ tự topo là duy nhất” | Nhiều đỉnh độc lập có thể đổi chỗ | Thêm tie-breaker nếu cần tất định |
| “Có link tức có quyền truy cập” | Quyền là chính sách độc lập | Kiểm tra quyền tại đối tượng đích |
| “Truy vấn theo cây không cần quan tâm thời gian” | Quan hệ có thể đổi trong lúc duyệt | Dùng snapshot/giao dịch phù hợp |

## 26. Bài tập vận dụng

### Bài 1 — Nhận diện mô hình

Cho các trường hợp:

1. Danh mục khóa học, mỗi danh mục có đúng một cha trừ gốc.
2. Mỗi khóa học có thể có hai hoặc nhiều môn tiên quyết, không cho phép vòng.
3. Mạng thiết bị với nhiều kết nối hai chiều và có tuyến dự phòng.
4. Học viên đăng ký nhiều khóa học, mỗi khóa có nhiều học viên.

Hãy chọn cây, DAG, đồ thị tổng quát hoặc mô hình quan hệ nhiều–nhiều phù hợp cho từng trường hợp, giải thích ngắn gọn.

### Bài 2 — Đếm cạnh trong cây

Một cây vô hướng hữu hạn có 15 nút. Có bao nhiêu cạnh? Nếu một đồ thị có 15 nút và 14 cạnh, có chắc là cây không? Cần thêm điều kiện gì?

### Bài 3 — Xác định cấu trúc cha–con

Cho:

~~~text
A -> NULL
B -> A
C -> A
D -> B
E -> C
~~~

Hãy nêu gốc, lá, các tổ tiên của D và độ sâu của E nếu gốc có độ sâu 0.

### Bài 4 — Chu trình trong quan hệ danh mục

Cho:

~~~text
A -> B
B -> C
C -> A
~~~

Ở đây mũi tên nghĩa là **nút con → cha**. Vì sao không thể là một cây có gốc? Nếu thêm một nút root bên ngoài, chu trình đó có tự biến mất không?

### Bài 5 — Cây hay DAG?

Một khóa “Thuật toán nâng cao” đòi hỏi cả “Cấu trúc dữ liệu” lẫn “Toán rời rạc”. Có thể xem quan hệ tiên quyết là cây không? Nếu muốn một cây điều hướng danh mục nhưng vẫn giữ được phụ thuộc, nên thiết kế ra sao?

### Bài 6 — Độ phức tạp biểu diễn

So sánh bộ nhớ của danh sách kề và ma trận kề trên đồ thị V nút, E cạnh. Với V=10.000 và E≈20.000, biểu diễn nào thường gọn hơn về bậc tăng trưởng?

### Bài 7 — BFS và DFS

Cho đồ thị có hướng:

~~~text
A -> B, A -> C
B -> D
C -> D, C -> E
D -> (không có cạnh)
E -> F
F -> (không có cạnh)
~~~

1. BFS từ A có thể tìm đường ít cạnh nhất tới D là gì?
2. Có đường có hướng từ D về A không?
3. Vì sao nên dùng visited khi đồ thị có chu trình?

### Bài 8 — Topological sort

Có cạnh:

~~~text
Programming -> DataStructures
DiscreteMath -> Algorithms
DataStructures -> Algorithms
~~~

Hãy viết hai thứ tự topo khác nhau và giải thích vì sao cả hai đều hợp lệ.

### Bài 9 — Thêm cạnh tạo chu trình

Đồ thị có các cạnh A → B, B → C. Muốn thêm C → A có hợp lệ nếu yêu cầu đồ thị là DAG không? Có thể kiểm tra tính hợp lệ bằng truy vấn đường đi nào trước khi thêm?

### Bài 10 — SQL và bất biến

Một bảng có category_id, name, parent_id với parent_id là khóa ngoại tự tham chiếu. Những bất biến nào vẫn chưa được bảo đảm chỉ bằng FOREIGN KEY và CHECK cấm parent_id = category_id?

### Bài 11 — Dữ liệu theo thời gian

Nhân viên P thuộc phòng A từ tháng 1 tới tháng 6, rồi thuộc phòng B từ tháng 7. Một truy vấn gộp lịch sử thấy P có hai phòng ban. Có thể kết luận quan hệ phòng ban hiện tại không thể là cây không? Vì sao?

### Bài 12 — Thiết kế ứng dụng thực tế

Một nền tảng học tập có danh mục theo cấp, khóa học xuất hiện trong nhiều lộ trình, quan hệ tiên quyết, thẻ chủ đề và đăng ký học viên. Hãy đề xuất các loại bảng/cấu trúc cần thiết, chỉ rõ quan hệ nào dùng cây và quan hệ nào là nhiều–nhiều hoặc DAG.

### Bài 13 — Tính nhất quán khi cập nhật

Hai giao dịch đồng thời thêm cạnh vào một đồ thị tiên quyết. Mỗi giao dịch tự kiểm tra rằng cạnh của mình không tạo chu trình trước khi ghi. Vì sao vẫn có thể xuất hiện chu trình sau khi cả hai giao dịch hoàn tất? Cần bảo vệ bất biến ở tầng nào?

### Bài 14 — Rủi ro về quyền và tài nguyên

Một API trả “mọi tài liệu liên quan” bằng cách duyệt đồ thị tham chiếu. Hãy nêu ít nhất bốn rủi ro liên quan tới quyền truy cập, chu trình, kết quả quá lớn hoặc dữ liệu thay đổi, và đề xuất cơ chế xử lý.

## 27. Gợi ý lời giải

**Bài 1.** (1) Cây hoặc rừng tùy số gốc; (2) DAG vì có thể nhiều môn tiên quyết và cấm vòng; (3) đồ thị vô hướng tổng quát nếu đường kết nối được xem đối xứng, có chu trình; (4) quan hệ nhiều–nhiều, có thể biểu diễn thành đồ thị hai phía hoặc bảng nối.

**Bài 2.** Cây có 15 nút có 14 cạnh. Nhưng chỉ có 14 cạnh chưa đủ; cần **liên thông** (hoặc tương đương: không chu trình cộng điều kiện phù hợp).

**Bài 3.** A là gốc. D và E là lá. Các tổ tiên của D là B, A. Độ sâu E là 2.

**Bài 4.** A, B, C tạo chu trình cha–con, nên không có chuỗi tổ tiên kết thúc ở gốc. Thêm root mà không cắt hoặc sửa chu trình không làm cấu trúc thành cây.

**Bài 5.** Không phải cây theo quan hệ tiên quyết vì một khóa học có thể nhận nhiều cạnh từ các môn khác nhau. Dùng **cây danh mục** riêng và **bảng cạnh tiên quyết** tạo DAG.

**Bài 6.** Danh sách kề O(V+E); ma trận kề O(V²). Với V=10.000 và E≈20.000, đồ thị rất thưa so với V², nên danh sách kề thường gọn hơn đáng kể, xét bậc tăng trưởng và biểu diễn hợp lý.

**Bài 7.** BFS có thể trả A → B → D (hoặc A → C → D nếu thứ tự duyệt khác), đều dài 2 cạnh. Không có đường D → A vì D không có cạnh đi ra. Visited ngăn lặp vô hạn khi có vòng và tránh xử lý một đỉnh nhiều lần.

**Bài 8.** Hai ví dụ: Programming, DiscreteMath, DataStructures, Algorithms; hoặc DiscreteMath, Programming, DataStructures, Algorithms. Chúng đều thỏa mọi cạnh u → v có u đứng trước v.

**Bài 9.** Không hợp lệ vì thêm C → A tạo vòng A → B → C → A. Trước khi thêm u → v, kiểm tra **v có đường đi tới u** không; ở đây kiểm tra đường A → C, kết quả có nên từ chối.

**Bài 10.** Chưa tự bảo đảm một gốc duy nhất, không có chu trình dài hơn 1, mọi nút tới được từ gốc, và các chính sách chuyển/xóa nhánh. Các quy tắc đó cần kiểm tra ở tầng được thiết kế phù hợp.

**Bài 11.** Không. Tại **mỗi thời điểm** P có thể thuộc đúng một phòng. Nhiều quan hệ trong toàn bộ lịch sử không đồng nghĩa cùng thời điểm có nhiều cha; cần mô hình thời gian hiệu lực.

**Bài 12.** Bảng **categories(id,parent_id)** cho cây; **courses** và **lessons** có ID riêng; **course_paths** và **path_courses** cho nhiều–nhiều; **course_prerequisites(prerequisite_id,course_id)** cho DAG; **tags** và **course_tags/lesson_tags** cho gắn thẻ; **enrollments(student_id,course_id,...)** cho đăng ký học viên. Không dùng một parent_id duy nhất để thay thế tất cả các quan hệ.

**Bài 13.** Hai giao dịch có thể kiểm tra trên các snapshot khác nhau, mỗi giao dịch không nhìn thấy cạnh còn đang được giao dịch kia thêm. Mỗi cạnh riêng lẻ có vẻ không tạo vòng, nhưng hai cạnh kết hợp có thể tạo vòng. Cần kiểm tra và ghi bằng cơ chế **giao dịch/cô lập/khóa hoặc đồng bộ** đủ để bảo vệ bất biến chung.

**Bài 14.** Rủi ro gồm chu trình gây lặp; người dùng bị lộ tài liệu đích không có quyền; truy vấn đồ thị quá sâu/quá rộng gây quá tải; dữ liệu cập nhật trong quá trình duyệt làm kết quả không nhất quán. Có thể dùng **visited**, kiểm tra quyền từng đối tượng, giới hạn độ sâu/số kết quả/timeout, phân trang và snapshot phù hợp; phải nói rõ kết quả là đầy đủ hay bị giới hạn.

## 28. Danh sách tự kiểm tra trước khi triển khai

- [ ] Đã xác định **đối tượng** và **ID ổn định** của từng nút?
- [ ] Đã tách biệt **loại quan hệ** thay vì gộp tất cả thành “parent”?
- [ ] Đã xác định hướng cạnh, tính đối xứng và ý nghĩa của từng quan hệ?
- [ ] Mỗi nút có **một cha hay nhiều cha** theo quan hệ chính?
- [ ] Có một gốc, nhiều gốc hay không cần gốc?
- [ ] Đã xác định **chu trình hợp lệ hay bị cấm** theo từng loại quan hệ?
- [ ] Đã phân biệt cây, rừng, DAG và đồ thị tổng quát?
- [ ] Đã chọn biểu diễn theo truy vấn: parent pointer, adjacency list, edge list hay matrix?
- [ ] Đã xác định bất biến cần bảo vệ khi thêm, xóa, di chuyển nút/cạnh?
- [ ] Có ràng buộc khóa ngoại, unique, check và kiểm tra chu trình phù hợp?
- [ ] Nếu dữ liệu cập nhật đồng thời, kiểm tra và ghi có **tính nhất quán** không?
- [ ] Khi dùng DFS/BFS, có cần visited để tránh chu trình?
- [ ] Khi dùng topo sort, có kiểm tra đồ thị là DAG không?
- [ ] Đã phân tích chi phí theo **V, E, d**, bộ nhớ và đặc điểm dữ liệu?
- [ ] Có giới hạn độ sâu/số nút cho yêu cầu truy vấn ngoài hệ thống?
- [ ] Có xử lý quyền tại đối tượng đích khi đi qua các liên kết?
- [ ] Có phân biệt quan hệ **hiện tại** và **lịch sử**?
- [ ] Có kiểm thử chu trình, nhiều cha, cạnh trùng, nút mồ côi, nhiều gốc và dữ liệu rất lớn?

## 29. Tổng kết

**Cây** mô hình hóa tốt quan hệ phân cấp với một gốc, một cha cho mỗi nút khác gốc, không có chu trình và đường đi duy nhất từ gốc đến từng nút. **Rừng** cho phép nhiều cây độc lập. **DAG** mô hình hóa những quan hệ phụ thuộc có hướng, không chu trình nhưng có thể có nhiều nguồn phụ thuộc. **Đồ thị tổng quát** biểu diễn các liên kết, đường đi, trọng số, nhiều loại cạnh và những chu trình có ý nghĩa thực tế.

Chọn mô hình đúng là chọn **đúng quan hệ**, chứ không chỉ chọn đúng cấu trúc để vẽ lên giao diện. Một sản phẩm có thể cần đồng thời **cây danh mục**, **DAG môn tiên quyết** và **quan hệ nhiều–nhiều** cho học viên, lộ trình, thẻ và tài liệu. Việc lưu dữ liệu có thể dựa trên SQL, danh sách kề hoặc một hệ quản trị đồ thị, tùy truy vấn và chi phí vận hành.

Khi thiết kế, hãy luôn hỏi: **“Quan hệ này có nghĩa gì, cho phép cấu trúc nào, cần truy vấn gì, và bất biến nào phải luôn đúng khi dữ liệu thay đổi?”** Trả lời được những câu hỏi đó sẽ giúp mô hình phản ánh thế giới thực, giúp thuật toán chạy đúng và giúp hệ thống mở rộng an toàn.

