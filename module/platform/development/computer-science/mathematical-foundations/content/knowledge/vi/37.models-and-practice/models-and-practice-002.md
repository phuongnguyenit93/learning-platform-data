# Chọn mô hình tập hợp, quan hệ, hàm hoặc đồ thị

Trong module **Computer Science Mathematical Foundations**, mô hình toán học giúp biến một tình huống thực tế thành cấu trúc có thể phân tích và xử lý bằng thuật toán. Bốn công cụ nền tảng thường gặp là **tập hợp**, **quan hệ**, **hàm** và **đồ thị**. Chúng có liên hệ với nhau nhưng biểu diễn những loại cấu trúc khác nhau: tập hợp mô tả các phần tử và phép gom nhóm; quan hệ mô tả những cặp hoặc bộ phần tử có liên hệ; hàm mô tả phép gán đầu ra theo quy tắc; đồ thị biểu diễn các đối tượng cùng những kết nối giữa chúng. Chọn đúng mô hình bắt đầu từ câu hỏi cần trả lời, các ràng buộc phải giữ và những thao tác hệ thống cần thực hiện.

## 1. Bắt đầu từ cấu trúc của vấn đề

Trước khi chọn một mô hình, hãy mô tả dữ liệu và hành vi bằng câu hỏi cụ thể:

- Những đối tượng nào tồn tại? Mỗi đối tượng có định danh và thuộc loại nào?
- Ta chỉ cần biết một đối tượng có thuộc một nhóm hay không?
- Ta cần mô tả những đối tượng nào có liên hệ với nhau?
- Mỗi đầu vào có đúng một đầu ra hay có thể có nhiều đầu ra?
- Có cần mô tả đường đi, chuỗi phụ thuộc, kết nối hoặc luồng giữa các đối tượng không?
- Hệ thống cần truy vấn, cập nhật hoặc tính toán điều gì thường xuyên?

Ví dụ, trong hệ thống đăng ký học phần:

- Tập hợp mô tả tập sinh viên và tập học phần.
- Quan hệ mô tả sinh viên nào đăng ký học phần nào.
- Hàm mô tả mã sinh viên ánh xạ tới hồ sơ duy nhất của sinh viên.
- Đồ thị mô tả học phần tiên quyết hoặc các phụ thuộc giữa các môn.

Một bài toán thực tế có thể cần nhiều mô hình cùng lúc. Mục tiêu là dùng mỗi mô hình cho đúng cấu trúc mà nó biểu diễn tốt.

## 2. Mô hình bằng tập hợp

**Tập hợp** là một bộ sưu tập các phần tử phân biệt, không xét thứ tự. Nếu `x` là phần tử của tập `A`, viết `x∈A`; nếu không thuộc, viết `x∉A`.

Ví dụ:

```text
Students = {sv01, sv02, sv03}
Courses  = {CS101, CS202, MA105}
```

Tập hợp phù hợp khi câu hỏi quan tâm đến việc một phần tử có thuộc một nhóm hay không, hoặc cần kết hợp, so sánh, lọc các nhóm.

### 2.1. Các phép toán tập hợp

Với hai tập `A` và `B`:

| Phép toán | Ký hiệu | Ý nghĩa |
|---|---|---|
| Hợp | `A∪B` | Phần tử thuộc `A` hoặc `B` hoặc cả hai |
| Giao | `A∩B` | Phần tử thuộc cả `A` và `B` |
| Hiệu | `A\B` | Phần tử thuộc `A` nhưng không thuộc `B` |
| Phần bù | `Aᶜ` | Phần tử của tập vũ trụ không thuộc `A` |
| Tập con | `A⊆B` | Mọi phần tử của `A` đều thuộc `B` |

Ví dụ, nếu `A` là tập sinh viên đăng ký môn cơ sở dữ liệu và `B` là tập sinh viên đăng ký môn mạng máy tính, thì `A∩B` là nhóm đăng ký cả hai môn, còn `A\B` là nhóm chỉ đăng ký cơ sở dữ liệu trong hai nhóm đang xét.

### 2.2. Tập hợp và tập đa phần tử

Theo định nghĩa toán học, tập hợp không chứa phần tử trùng lặp. Nếu dữ liệu cần giữ số lần xuất hiện hoặc số lượng, ta cần cấu trúc khác như đa tập (multiset), danh sách hoặc bảng đếm.

Ví dụ, tập `{a,a,b}` bằng `{a,b}`. Nhưng danh sách `[a,a,b]` giữ hai lần xuất hiện của `a`. Nhầm tập hợp với danh sách có thể làm mất thông tin về thứ tự hoặc số lần lặp.

### 2.3. Khi nào chọn tập hợp?

Chọn tập hợp khi:

- Quan tâm đến thành viên của một nhóm.
- Thứ tự không quan trọng.
- Mỗi phần tử chỉ cần xuất hiện một lần.
- Cần thực hiện hợp, giao, hiệu, kiểm tra tập con hoặc loại trùng.

Ví dụ: tập quyền người dùng `{read, write, export}` phù hợp để mô tả người dùng có những quyền nào. Nếu cần biết ai cấp quyền, cấp vào lúc nào hoặc quyền được kế thừa từ nhóm nào, chỉ một tập quyền là chưa đủ; cần thêm quan hệ hoặc dữ liệu có cấu trúc.

## 3. Mô hình bằng quan hệ

Cho hai tập `A` và `B`. Một **quan hệ hai ngôi** từ `A` đến `B` là một tập con của tích Descartes:

```text
R ⊆ A×B
A×B = {(a,b) | a∈A và b∈B}
```

Nếu `(a,b)∈R`, ta nói `a` có quan hệ `R` với `b`, và có thể viết `aRb`.

Khác với hàm, một phần tử của `A` có thể liên hệ với không phần tử nào, một phần tử hoặc nhiều phần tử của `B`. Nhiều phần tử trong `A` cũng có thể liên hệ với cùng một phần tử trong `B`.

### 3.1. Ví dụ quan hệ đăng ký học phần

Cho:

```text
S = {sv01, sv02, sv03}
C = {CS101, CS202}
```

Quan hệ `Enroll⊆S×C` có thể là:

```text
Enroll = {
  (sv01, CS101),
  (sv01, CS202),
  (sv02, CS101),
  (sv03, CS202)
}
```

`sv01` đăng ký hai học phần; `CS101` có hai sinh viên đăng ký. Đây là quan hệ nhiều-nhiều, không phải hàm từ sinh viên sang học phần.

### 3.2. Miền xác định và miền giá trị của quan hệ

Với quan hệ `R⊆A×B`:

- Miền xác định của quan hệ là tập các phần tử `a∈A` xuất hiện trong ít nhất một cặp của `R`.
- Miền ảnh là tập các phần tử `b∈B` xuất hiện trong ít nhất một cặp của `R`.

Không phải mọi phần tử của `A` hoặc `B` đều phải xuất hiện trong quan hệ.

### 3.3. Quan hệ trên một tập

Quan hệ hai ngôi **trên** tập `A` là tập con `R⊆A×A`. Ví dụ quan hệ “nhỏ hơn” trên số nguyên, quan hệ “cùng lớp” trên sinh viên hoặc quan hệ “có thể truy cập” trên tài nguyên.

Một số tính chất thường dùng:

- **Phản xạ:** `aRa` với mọi `a∈A`.
- **Đối xứng:** nếu `aRb` thì `bRa`.
- **Phản đối xứng:** nếu `aRb` và `bRa` thì `a=b`.
- **Bắc cầu:** nếu `aRb` và `bRc` thì `aRc`.

Quan hệ tương đương là quan hệ phản xạ, đối xứng và bắc cầu. Nó chia tập thành các lớp tương đương rời nhau. Quan hệ thứ tự bộ phận là quan hệ phản xạ, phản đối xứng và bắc cầu.

Ví dụ, “có cùng ngày sinh” là quan hệ tương đương trên tập người; “là tập con của” là quan hệ thứ tự bộ phận trên tập các tập hợp.

### 3.4. Quan hệ nhiều ngôi

Không phải mọi quan hệ đều chỉ nối hai tập. Một quan hệ ba ngôi có dạng:

```text
R ⊆ A×B×C
```

Ví dụ, một bản ghi phân công có thể gồm `(nhân viên, dự án, vai trò)`. Trong cơ sở dữ liệu, một bảng có nhiều cột thường biểu diễn một quan hệ nhiều ngôi giữa các miền giá trị.

### 3.5. Khi nào chọn quan hệ?

Chọn quan hệ khi:

- Một đối tượng có thể liên hệ với nhiều đối tượng khác.
- Quan hệ không nhất thiết xác định duy nhất một kết quả.
- Cần mô tả tính đối xứng, bắc cầu, thứ tự hoặc tương đương.
- Cần biểu diễn ghép cặp, đăng ký, quyền truy cập, phụ thuộc hoặc tương thích.

Nếu dữ liệu quan hệ có thuộc tính như thời điểm, trạng thái hoặc vai trò, có thể mô hình mỗi liên kết thành một bản ghi có khóa và các thuộc tính bổ sung.

## 4. Mô hình bằng hàm

Một **hàm** `f:A→B` gán cho mỗi phần tử `a∈A` đúng một phần tử `b∈B`, ký hiệu `f(a)=b`.

Hai yêu cầu tạo nên định nghĩa hàm:

1. **Tồn tại:** mọi phần tử trong miền xác định `A` đều có đầu ra.
2. **Duy nhất:** mỗi đầu vào chỉ có một đầu ra.

Hàm không yêu cầu các đầu vào khác nhau phải có đầu ra khác nhau. Nhiều đầu vào có thể cùng ánh xạ tới một đầu ra.

### 4.1. Hàm là một quan hệ đặc biệt

Đồ thị của hàm `f:A→B` là tập các cặp:

```text
Graph(f) = {(a,f(a)) | a∈A}
```

Đây là quan hệ con của `A×B`, nhưng mỗi `a∈A` xuất hiện đúng một lần ở vị trí đầu tiên. Vì thế mọi hàm toàn phần đều là một quan hệ có tính tồn tại và duy nhất theo đầu vào.

Ví dụ, `studentIdToEmail` là hàm nếu mỗi mã sinh viên hợp lệ có đúng một địa chỉ email chính được xác định tại thời điểm xét. Nếu một sinh viên có nhiều email, mô hình đó là quan hệ hoặc hàm sang một tập email, tùy câu hỏi.

### 4.2. Hàm toàn phần và hàm từng phần

Hàm toàn phần `f:A→B` phải xác định cho mọi phần tử của `A`. Hàm từng phần có thể không xác định ở một số đầu vào.

Ví dụ phép chia `f(x,y)=x/y` trên số thực không xác định khi `y=0`. Có thể mô hình nó là hàm từng phần trên miền:

```text
D = {(x,y)∈ℝ² | y≠0}
f: D → ℝ
```

Hoặc thiết kế hàm có kiểu kết quả biểu thị khả năng thất bại, chẳng hạn `Option<Result>` hay `Either<Error, Value>` trong lập trình.

### 4.3. Đơn ánh, toàn ánh và song ánh

Với `f:A→B`:

- **Đơn ánh (injective):** `f(a₁)=f(a₂)` kéo theo `a₁=a₂`. Hai đầu vào khác nhau không bị gộp thành cùng đầu ra.
- **Toàn ánh (surjective):** với mọi `b∈B`, tồn tại `a∈A` sao cho `f(a)=b`. Mọi phần tử đối miền đều được đạt tới.
- **Song ánh (bijective):** vừa đơn ánh vừa toàn ánh; mỗi phần tử của `B` tương ứng với đúng một phần tử của `A`.

Song ánh có hàm ngược `f⁻¹:B→A`. Đơn ánh nhưng không toàn ánh có thể có hàm ngược từ ảnh `f(A)` sang `A`, còn toàn ánh nhưng không đơn ánh không có hàm ngược dạng hàm đơn trị trên toàn `B`.

### 4.4. Hàm hợp thành

Nếu `f:A→B` và `g:B→C`, hợp thành là:

```text
(g∘f)(a)=g(f(a))
```

Hợp thành cho phép nối các bước biến đổi. Ví dụ mã sinh viên ánh xạ sang hồ sơ, rồi hồ sơ ánh xạ sang khoa quản lý. Cần bảo đảm đầu ra của hàm trước thuộc miền xác định của hàm sau.

### 4.5. Khi nào chọn hàm?

Chọn hàm khi:

- Mỗi đầu vào phải xác định đúng một kết quả.
- Cần mô tả phép biến đổi, tra cứu hoặc tính toán xác định.
- Cần phân tích tính đơn ánh, toàn ánh, song ánh hoặc khả nghịch.
- Cần ghép nhiều bước xử lý theo quy tắc rõ ràng.

Nếu một đầu vào có thể cho nhiều kết quả hợp lệ, đừng ép dữ liệu thành hàm đơn trị nếu không có quy tắc chọn một kết quả. Hãy dùng quan hệ hoặc hàm trả về một tập kết quả.

## 5. Mô hình bằng đồ thị

**Đồ thị** là cấu trúc gồm tập đỉnh và tập cạnh nối các đỉnh. Đồ thị phù hợp khi mối quan tâm chính là cấu trúc kết nối, đường đi, chu trình, thành phần liên thông hoặc luồng.

Đồ thị vô hướng đơn thường được định nghĩa:

```text
G=(V,E)
E ⊆ {{u,v} | u,v∈V, u≠v}
```

Đồ thị có hướng tổng quát thường được định nghĩa:

```text
G=(V,E)
E ⊆ V×V
```

Với đồ thị có hướng, cạnh `(u,v)` đi từ `u` tới `v`; nói chung `(u,v)` khác `(v,u)`. Với đồ thị vô hướng, cạnh `{u,v}` không có hướng.

### 5.1. Đỉnh, cạnh và bậc

- **Đỉnh (vertex):** biểu diễn một đối tượng.
- **Cạnh (edge):** biểu diễn một kết nối giữa hai đỉnh.
- **Bậc của đỉnh:** số cạnh kề với đỉnh trong đồ thị vô hướng.
- **Bậc vào:** số cạnh đi vào một đỉnh trong đồ thị có hướng.
- **Bậc ra:** số cạnh đi ra khỏi một đỉnh trong đồ thị có hướng.

Đồ thị có thể có trọng số trên cạnh, chẳng hạn khoảng cách, chi phí, thời gian hoặc dung lượng. Khi đó ta có thể mô hình trọng số bằng hàm `w:E→ℝ`.

### 5.2. Đường đi và chu trình

Đường đi là một dãy đỉnh mà hai đỉnh liên tiếp được nối bằng cạnh phù hợp với hướng của đồ thị. Đường đi khép kín có đỉnh đầu trùng đỉnh cuối là một chu trình.

Ví dụ:

```text
A → B → D
A → C → D
```

Nếu cạnh có trọng số, chi phí đường đi là tổng trọng số các cạnh trên đường. Bài toán đường đi ngắn nhất tìm đường có tổng trọng số nhỏ nhất trong số các đường đi hợp lệ.

### 5.3. Đồ thị có hướng không chu trình

Đồ thị có hướng không chu trình (DAG) là đồ thị có hướng không chứa chu trình có hướng. DAG thích hợp để biểu diễn thứ tự phụ thuộc:

- Một công việc phải hoàn thành trước công việc khác.
- Một học phần là tiên quyết của học phần khác.
- Một bước xây dựng phần mềm phụ thuộc vào đầu ra của bước trước.

DAG có thứ tự tô-pô: sắp xếp các đỉnh sao cho mọi cạnh `u→v` đặt `u` trước `v`. Nếu đồ thị có chu trình, không tồn tại thứ tự tô-pô.

### 5.4. Khi nào chọn đồ thị?

Chọn đồ thị khi:

- Cần mô tả mạng lưới kết nối giữa các đối tượng.
- Cần tìm đường đi, chu trình, vùng liên thông hoặc đường đi ngắn nhất.
- Quan hệ phụ thuộc tạo thành mạng thay vì chỉ một chuỗi.
- Cần phân tích cấu trúc toàn cục của kết nối.

Đồ thị có hướng thường phù hợp với quan hệ không đối xứng như phụ thuộc hoặc luồng theo chiều. Đồ thị vô hướng phù hợp với kết nối hai chiều như quan hệ bạn bè không định hướng hoặc đường đi hai chiều.

## 6. Quan hệ và đồ thị có liên hệ như thế nào?

Một quan hệ hai ngôi `R⊆A×A` có thể được biểu diễn thành đồ thị có hướng:

- Mỗi phần tử của `A` là một đỉnh.
- Mỗi cặp `(a,b)∈R` là một cạnh có hướng `a→b`.

Vì vậy, đồ thị có hướng là cách trực quan hóa một quan hệ hai ngôi trên tập đỉnh. Tuy nhiên, trong thực hành, từ “đồ thị” thường nhấn mạnh cấu trúc mạng và các thuật toán trên mạng, còn “quan hệ” nhấn mạnh điều kiện logic mà các cặp phần tử phải thỏa.

Ví dụ quan hệ tiên quyết `Prereq⊆Courses×Courses` có thể biểu diễn bằng đồ thị có hướng. Nếu `CS101` là tiên quyết của `CS202`, ta có cạnh `CS101→CS202`.

Với quan hệ tương đương, đồ thị tương ứng có cạnh tự vòng và các cặp cạnh hai chiều theo tính đối xứng; với quan hệ thứ tự, đồ thị có hướng biểu diễn các cặp so sánh. Việc dùng thuật toán đồ thị có thể giúp kiểm tra tính chất như khả đạt hoặc chu trình.

## 7. So sánh nhanh bốn mô hình

| Mô hình | Cấu trúc cốt lõi | Câu hỏi điển hình | Ví dụ |
|---|---|---|---|
| Tập hợp | Các phần tử phân biệt | Phần tử nào thuộc nhóm? | Tập người dùng có quyền `read` |
| Quan hệ | Tập các cặp/bộ phần tử | Đối tượng nào liên hệ với đối tượng nào? | Sinh viên đăng ký học phần |
| Hàm | Mỗi đầu vào có đúng một đầu ra | Đầu vào này cho kết quả nào? | Mã sinh viên → hồ sơ |
| Đồ thị | Đỉnh và cạnh | Kết nối, đường đi hoặc phụ thuộc ra sao? | Mạng máy tính, DAG công việc |

Đây không phải bốn lựa chọn loại trừ nhau. Tập hợp thường tạo tập đỉnh; quan hệ có thể tạo cạnh; hàm có thể gán thuộc tính hoặc trọng số cho đỉnh/cạnh; đồ thị gom các kết nối thành một cấu trúc để phân tích.

## 8. Ví dụ tổng hợp: hệ thống học phần

Giả sử hệ thống cần quản lý sinh viên, học phần, đăng ký và điều kiện tiên quyết.

**Tập hợp đối tượng:**

```text
Students = {sv01, sv02, sv03}
Courses  = {CS101, CS202, MA105}
```

**Quan hệ đăng ký:**

```text
Enroll ⊆ Students × Courses
Enroll = {(sv01,CS101), (sv01,MA105), (sv02,CS101)}
```

**Hàm tra cứu hồ sơ:**

```text
studentProfile: Students → Profiles
```

Mỗi mã sinh viên xác định đúng một hồ sơ trong tập `Profiles`.

**Đồ thị tiên quyết:**

```text
V = Courses
E = {(CS101,CS202), (MA105,CS202)}
```

Đồ thị có hướng cho biết `CS101` và `MA105` phải được hoàn thành trước `CS202`. Nếu đồ thị là DAG, có thể tìm thứ tự học hợp lệ bằng sắp xếp tô-pô.

Trong mô hình này, câu hỏi “ai đăng ký môn nào?” được trả lời bằng quan hệ `Enroll`; câu hỏi “mã này là hồ sơ nào?” được trả lời bằng hàm; câu hỏi “môn nào phải học trước?” được trả lời bằng đồ thị phụ thuộc.

## 9. Ví dụ tổng hợp: quyền truy cập tài nguyên

Xét tập người dùng `U`, tập tài nguyên `R` và tập quyền `P={read,write,delete}`.

- Tập hợp `Editors⊆U` mô tả nhóm người dùng có vai trò biên tập.
- Quan hệ `Grant⊆U×R×P` mô tả người dùng nào có quyền gì trên tài nguyên nào.
- Hàm `owner:R→U` gán mỗi tài nguyên cho một chủ sở hữu duy nhất nếu chính sách yêu cầu như vậy.
- Đồ thị có hướng có thể mô tả quan hệ kế thừa vai trò hoặc phụ thuộc giữa nhóm quyền.

Không nên dùng một hàm `user→resource` để mô tả cấp quyền vì một người có thể truy cập nhiều tài nguyên và một tài nguyên có thể được nhiều người truy cập. Cấu trúc tự nhiên ở đây là quan hệ nhiều-nhiều có thêm thuộc tính quyền.

## 10. Ví dụ tổng hợp: mạng máy tính

Cho tập thiết bị `V` và các kết nối mạng `E`.

- Nếu liên kết hai thiết bị có thể truyền theo cả hai chiều, dùng đồ thị vô hướng.
- Nếu luồng chỉ đi theo một chiều, dùng đồ thị có hướng.
- Nếu mỗi liên kết có độ trễ hoặc băng thông, gắn trọng số hoặc thuộc tính cho cạnh.
- Nếu cần biết thiết bị nào tồn tại, tập hợp `V` là đủ.
- Nếu cần ánh xạ địa chỉ IP sang thiết bị nội bộ duy nhất tại một thời điểm, có thể dùng hàm từ địa chỉ sang thiết bị, nếu quy tắc định danh bảo đảm tính duy nhất.

Đường đi ngắn nhất, khả năng kết nối và luồng cực đại là các câu hỏi cấu trúc đồ thị; kiểm tra thiết bị thuộc mạng là câu hỏi tập hợp; ánh xạ địa chỉ là câu hỏi hàm.

## 11. Chuyển mô hình toán học thành cấu trúc dữ liệu

Mô hình toán học mô tả ý nghĩa; cấu trúc dữ liệu quyết định cách lưu và truy vấn. Một mô hình có thể có nhiều cách cài đặt.

| Mô hình | Cấu trúc dữ liệu thường dùng | Thao tác phù hợp |
|---|---|---|
| Tập hợp | Hash set, cây cân bằng, bitset | Kiểm tra thành viên, hợp/giao, loại trùng |
| Quan hệ | Bảng cặp, bảng nhiều cột, chỉ mục hai chiều | Liệt kê cặp, truy vấn theo một đầu hoặc nhiều thuộc tính |
| Hàm | Mảng, hash map, bảng ánh xạ | Tra cứu một đầu vào, cập nhật giá trị |
| Đồ thị | Danh sách kề, ma trận kề, danh sách cạnh | Duyệt, tìm đường, kiểm tra liên thông |

### 11.1. Tập hợp

Hash set thường hỗ trợ kiểm tra thành viên trung bình gần `O(1)` trong mô hình băm phù hợp; cây cân bằng thường hỗ trợ `O(log n)` và giữ thứ tự; bitset hiệu quả khi miền phần tử là một tập chỉ số nhỏ, hữu hạn.

### 11.2. Quan hệ

Quan hệ có thể lưu dưới dạng bảng các cặp `(a,b)`. Nếu truy vấn thường xuyên theo `a`, tạo chỉ mục theo cột `a`; nếu truy vấn theo `b`, cần chỉ mục theo `b`. Một bảng không có chỉ mục phù hợp có thể phải quét nhiều dòng.

### 11.3. Hàm

Hash map phù hợp khi cần ánh xạ khóa tới giá trị. Mảng phù hợp nếu miền khóa là chỉ số nguyên liên tiếp và có kích thước vừa phải. Cần xác định rõ chính sách khi khóa không tồn tại hoặc giá trị bị thay đổi.

### 11.4. Đồ thị

- **Danh sách kề:** lưu các láng giềng của từng đỉnh; thường tiết kiệm bộ nhớ với đồ thị thưa.
- **Ma trận kề:** lưu `A[i][j]` cho biết có cạnh hay không; phù hợp với đồ thị dày hoặc khi cần kiểm tra cạnh nhanh.
- **Danh sách cạnh:** lưu toàn bộ các cạnh; tiện cho một số thuật toán xử lý cạnh theo trọng số.

Với `|V|=n` và `|E|=m`, danh sách kề thường cần bộ nhớ `O(n+m)`, còn ma trận kề cần `O(n²)`. Chọn cấu trúc theo mật độ cạnh và các truy vấn chính.

## 12. Chọn mô hình dựa trên truy vấn

Cùng một tập dữ liệu có thể được mô hình hóa theo nhiều cách. Hãy xem thao tác nào là trọng tâm:

| Nhu cầu | Mô hình nên cân nhắc |
|---|---|
| Kiểm tra một phần tử thuộc nhóm | Tập hợp |
| Tìm tất cả cặp thỏa một điều kiện | Quan hệ |
| Tính một đầu ra duy nhất từ đầu vào | Hàm |
| Tìm đường giữa hai đối tượng | Đồ thị |
| Kiểm tra có chu trình phụ thuộc không | Đồ thị có hướng |
| Chia đối tượng thành các nhóm tương đương | Quan hệ tương đương và lớp tương đương |
| Xác định thứ tự trước-sau | Quan hệ thứ tự hoặc DAG |
| Gán trọng số/thuộc tính cho từng kết nối | Đồ thị có trọng số hoặc quan hệ có thuộc tính |

Ví dụ, nếu ứng dụng chủ yếu hỏi “ai có thể tới máy chủ nào?”, có thể dùng quan hệ khả truy cập hoặc đồ thị có hướng. Nếu còn cần tìm đường truyền cụ thể và chi phí, đồ thị là mô hình tự nhiên hơn.

## 13. Một quy trình chọn mô hình

1. **Xác định đối tượng:** liệt kê các loại phần tử và tập vũ trụ tương ứng.
2. **Xác định câu hỏi:** ghi rõ kết quả mà hệ thống phải trả lời.
3. **Xác định cấu trúc:** chỉ có thành viên, có cặp liên hệ, có ánh xạ đơn trị hay có mạng kết nối?
4. **Kiểm tra tính duy nhất:** mỗi đầu vào có bắt buộc có đúng một đầu ra không? Nếu không, tránh mô hình hàm đơn trị.
5. **Kiểm tra hướng:** quan hệ có đối xứng hay không? Nếu hướng quan trọng, dùng cặp có thứ tự hoặc cạnh có hướng.
6. **Kiểm tra thuộc tính:** liên kết có thời gian, trọng số, vai trò hoặc trạng thái không?
7. **Nêu bất biến:** điều gì luôn phải đúng, chẳng hạn mỗi mã sinh viên ánh xạ tới một hồ sơ, hoặc đồ thị tiên quyết không có chu trình.
8. **Chọn cấu trúc lưu trữ:** cân nhắc số phần tử, số liên kết, tần suất truy vấn và cập nhật.
9. **Chọn thuật toán:** dùng phép toán tập hợp, truy vấn quan hệ, tra cứu hàm hoặc thuật toán đồ thị theo câu hỏi.
10. **Kiểm tra bằng ví dụ nhỏ:** thử trường hợp rỗng, trùng lặp, không có liên kết, nhiều kết quả và chu trình nếu phù hợp.
11. **Đánh giá giới hạn:** xác định thông tin nào mô hình đã bỏ qua và điều đó có ảnh hưởng đến câu hỏi hay không.

## 14. Các bất biến giúp kiểm tra mô hình

Mô hình tốt cần các quy tắc có thể kiểm tra:

- **Tập hợp:** phần tử không trùng; mọi phần tử thuộc đúng miền vũ trụ.
- **Quan hệ đăng ký:** mỗi cặp chỉ xuất hiện một lần nếu đăng ký trùng không có ý nghĩa; hai đầu của cặp phải thuộc đúng tập.
- **Hàm:** mỗi đầu vào thuộc miền xác định có đúng một đầu ra.
- **Đồ thị:** mỗi cạnh nối các đỉnh hợp lệ; hướng và trọng số tuân theo quy ước.
- **DAG:** không tồn tại chu trình có hướng.

Những bất biến này có thể được diễn đạt bằng logic, dùng làm điều kiện kiểm tra dữ liệu hoặc làm hậu điều kiện của thao tác cập nhật.

## 15. Mô hình sai thường bắt nguồn từ giả định sai

**Ép quan hệ nhiều-nhiều thành hàm:** nếu một sinh viên đăng ký nhiều học phần, hàm `student→course` không thể biểu diễn toàn bộ đăng ký nếu không thay đổi kiểu đầu ra thành tập học phần hoặc dùng quan hệ.

**Dùng tập hợp khi thứ tự quan trọng:** tập `{A,B,C}` không biểu diễn được thứ tự xử lý `A` trước `B` trước `C`. Cần danh sách, quan hệ thứ tự hoặc đồ thị phụ thuộc.

**Dùng đồ thị vô hướng cho quan hệ có hướng:** nếu `A` phụ thuộc `B`, không thể suy ra `B` phụ thuộc `A`. Dùng cạnh có hướng để giữ đúng ý nghĩa.

**Bỏ thuộc tính của liên kết:** nếu một người có quyền `read` trên tài liệu nhưng người khác có quyền `write`, chỉ lưu cạnh người-dữ liệu sẽ làm mất loại quyền. Cần quan hệ ba ngôi hoặc cạnh có nhãn.

**Không xác định miền và đối miền của hàm:** một ánh xạ có thể có vẻ duy nhất trên dữ liệu hiện tại nhưng vi phạm tính toàn phần khi xuất hiện khóa mới. Phải nêu rõ miền áp dụng.

**Bỏ qua thời gian:** quan hệ đăng ký hoặc quyền truy cập có thể thay đổi theo học kỳ hoặc thời điểm. Nếu thời gian ảnh hưởng câu trả lời, cần đưa thời gian vào thuộc tính hoặc chỉ số của mô hình.

## 16. Độ phức tạp và khả năng mở rộng

Không có một mô hình luôn nhanh nhất. Chi phí phụ thuộc cách biểu diễn và thao tác:

- Kiểm tra thành viên trong hash set thường có chi phí trung bình `O(1)`; trường hợp xấu có thể cao hơn tùy hàm băm và cách xử lý va chạm.
- Tra cứu khóa trong hash map thường có chi phí trung bình `O(1)`; cây cân bằng thường là `O(log n)`.
- Duyệt toàn bộ quan hệ có `m` cặp cần ít nhất `O(m)` thời gian.
- BFS hoặc DFS trên đồ thị lưu bằng danh sách kề chạy trong `O(|V|+|E|)`.
- Kiểm tra một cạnh trong ma trận kề thường là `O(1)`, nhưng cần `O(|V|²)` bộ nhớ.

Phân tích phải dựa trên kích thước dữ liệu thực tế và kiểu truy vấn. Nếu số đỉnh lớn nhưng số cạnh ít, ma trận kề có thể lãng phí bộ nhớ. Nếu số truy vấn cạnh cực lớn trên đồ thị dày, ma trận kề có thể đáng cân nhắc.

## 17. Tự kiểm tra bằng các câu hỏi thiết kế

Trước khi hoàn tất một mô hình, hãy trả lời:

1. Các phần tử có phân biệt hay có thể trùng?
2. Thứ tự giữa các phần tử có ý nghĩa không?
3. Một đầu vào có thể liên hệ với nhiều đầu ra không?
4. Quan hệ có đối xứng không?
5. Có cần đường đi hoặc chu trình không?
6. Mỗi liên kết có trọng số, nhãn hoặc thời gian không?
7. Có điều kiện duy nhất nào cần được bảo đảm?
8. Những thao tác nào xảy ra thường xuyên nhất?
9. Dữ liệu có thể tăng đến quy mô nào?
10. Mô hình có giữ đủ thông tin để trả lời câu hỏi của ứng dụng không?

## 18. Bài tập tự kiểm tra

**Bài 1.** Một nhóm gồm các mã người dùng không lặp, không quan tâm thứ tự. Chọn mô hình nào?

Đáp án: tập hợp. Mỗi người dùng là một phần tử; kiểm tra thành viên và phép hợp/giao là các thao tác tự nhiên.

**Bài 2.** Một sinh viên có thể đăng ký nhiều học phần và một học phần có nhiều sinh viên. Chọn mô hình nào?

Đáp án: quan hệ nhiều-nhiều `Enroll⊆Students×Courses`.

**Bài 3.** Mỗi mã nhân viên xác định đúng một hồ sơ nhân viên. Chọn mô hình nào?

Đáp án: hàm `profile:EmployeeId→Profile`, với giả thiết mỗi mã hợp lệ có đúng một hồ sơ.

**Bài 4.** Các công việc phụ thuộc vào nhau; cần biết thứ tự thực hiện và phát hiện vòng phụ thuộc. Chọn mô hình nào?

Đáp án: đồ thị có hướng. Nếu quy trình hợp lệ không có vòng phụ thuộc, cấu trúc là DAG và có thể sắp xếp tô-pô.

**Bài 5.** Quan hệ “cùng lớp” trên sinh viên cần thỏa những tính chất nào để phân nhóm?

Đáp án: phản xạ, đối xứng và bắc cầu; khi đó nó là quan hệ tương đương và chia sinh viên thành các lớp tương đương.

**Bài 6.** Một địa chỉ IP có thể ánh xạ tới nhiều thiết bị trong hệ thống NAT theo các cổng khác nhau. Hàm `IP→Device` có đủ không?

Đáp án: không nếu IP không xác định duy nhất thiết bị. Cần đưa cổng/giao thức/thời điểm vào khóa hoặc mô hình bằng quan hệ thích hợp.

**Bài 7.** Mạng đường có độ dài trên mỗi cạnh và cần tìm tuyến ngắn nhất. Chọn mô hình nào?

Đáp án: đồ thị có trọng số; trọng số cạnh biểu diễn độ dài và thuật toán đường đi ngắn nhất trả về tuyến có tổng trọng số nhỏ nhất.

**Bài 8.** Một tài nguyên có thể được nhiều người dùng truy cập với các quyền khác nhau. Mô hình nào giữ đủ thông tin?

Đáp án: quan hệ ba ngôi `Grant⊆Users×Resources×Permissions`, hoặc đồ thị có cạnh mang nhãn quyền.

## 19. Tóm lược lựa chọn

- Dùng **tập hợp** khi chỉ cần biểu diễn thành viên của một nhóm không có thứ tự và không lặp.
- Dùng **quan hệ** khi cần ghi nhận những cặp hoặc bộ đối tượng có liên hệ, đặc biệt khi một phần tử có thể liên hệ với nhiều phần tử khác.
- Dùng **hàm** khi mỗi đầu vào phải xác định đúng một đầu ra và cần mô tả phép gán hoặc biến đổi đơn trị.
- Dùng **đồ thị** khi cấu trúc kết nối, hướng, đường đi, chu trình hoặc phụ thuộc là trọng tâm.

Các mô hình có thể kết hợp: tập hợp xác định đỉnh và miền giá trị; quan hệ xác định liên kết; hàm gán thuộc tính; đồ thị tổ chức các liên kết để phân tích mạng. Hãy bắt đầu từ câu hỏi cần trả lời, kiểm tra giả định về số lượng kết quả và hướng liên hệ, xác định bất biến, rồi mới chọn cách lưu trữ và thuật toán. Một mô hình phù hợp giữ đúng thông tin cần thiết và làm cho các thao tác quan trọng trở nên rõ ràng.
