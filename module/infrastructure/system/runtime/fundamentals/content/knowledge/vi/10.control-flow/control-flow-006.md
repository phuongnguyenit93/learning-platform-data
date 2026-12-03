# Đệ quy, độ sâu lời gọi và nguy cơ tràn ngăn xếp

Đệ quy là cách tổ chức điều khiển trong đó một thao tác gọi lại chính nó, trực tiếp hoặc thông qua một chuỗi thao tác khác. Cách làm này thường diễn đạt tự nhiên những bài toán có cấu trúc lặp lại như cây, đồ thị, phân hoạch hoặc xử lý dữ liệu lồng nhau. Nhưng mỗi lần gọi có thể cần lưu trạng thái để tiếp tục sau khi lời gọi con hoàn tất. Khi số lời gọi đang chờ tăng quá lớn, chương trình có thể vượt giới hạn tài nguyên dành cho ngăn xếp và gặp **tràn ngăn xếp** (*stack overflow*).

Bài học thuộc chương **Điều khiển thực thi** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không phụ thuộc vào một ngôn ngữ lập trình cụ thể. Trọng tâm là quan hệ giữa đệ quy, chuỗi lời gọi, trạng thái lưu khi gọi hàm, giới hạn ngăn xếp và cách lựa chọn mô hình thực thi phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích đệ quy trực tiếp, đệ quy gián tiếp và đệ quy tương hỗ.
2. Mô tả vai trò của call stack và stack frame trong chuỗi lời gọi.
3. Phân biệt độ sâu đệ quy, tổng số lời gọi, thời gian xử lý và lượng bộ nhớ cần dùng.
4. Nhận diện điều kiện dừng, tiến triển của bài toán và các nguyên nhân gây đệ quy vô hạn.
5. Giải thích vì sao độ sâu lời gọi lớn có thể gây stack overflow.
6. Đánh giá tail recursion và hiểu giới hạn của tối ưu hóa lời gọi đuôi.
7. Chuyển một cách giải đệ quy sang vòng lặp, stack tường minh hoặc cấu trúc dữ liệu phù hợp.
8. Kiểm thử và kiểm soát rủi ro độ sâu lời gọi trong runtime thực tế.

## 1. Đệ quy là gì?

**Đệ quy** (*recursion*) là cách một thao tác giải quyết bài toán bằng cách gọi lại chính nó trên một bài toán con. Lời gọi có thể trực tiếp hoặc gián tiếp.

- **Đệ quy trực tiếp:** thao tác A gọi lại A.
- **Đệ quy gián tiếp / tương hỗ:** A gọi B, rồi B gọi lại A; hoặc nhiều thao tác tạo thành chu trình gọi.
- **Đệ quy cấu trúc:** lời gọi đi theo cấu trúc dữ liệu, chẳng hạn mỗi nút cây gọi xử lý các nút con.
- **Đệ quy theo trạng thái:** lời gọi tiếp tục với một trạng thái nhỏ hơn hoặc gần điều kiện kết thúc hơn.

Ví dụ khái niệm: để tính tổng các phần tử trong một danh sách, có thể lấy phần tử đầu rồi cộng với tổng của phần còn lại. Bài toán lớn được rút thành bài toán nhỏ hơn.

```text
sum(list):
    nếu list rỗng:
        trả về 0
    ngược lại:
        trả về phần tử đầu + sum(phần còn lại)
```

Đây là giả mã trung lập với ngôn ngữ. Nó mô tả ý tưởng, chưa quyết định runtime lưu trạng thái lời gọi bằng stack máy, frame trên heap, hay một cơ chế khác.

### 1.1. Đệ quy trực tiếp

```mermaid
flowchart TD
    A["process(n)"] -->|"gọi process(n-1)"| B["process(n-1)"]
    B -->|"gọi process(n-2)"| C["process(n-2)"]
    C -->|"gọi process(n-3)"| D["..."]
    D --> E["Điều kiện dừng"]
```

Mỗi lời gọi tạo một bước tiến sâu hơn trong chuỗi. Khi đạt điều kiện dừng, các lời gọi đang chờ lần lượt tiếp tục phần công việc còn lại rồi trả kết quả.

### 1.2. Đệ quy tương hỗ

```mermaid
flowchart LR
    A["check_even(n)"] -->|"gọi"| B["check_odd(n-1)"]
    B -->|"gọi"| A
```

Đệ quy tương hỗ vẫn tạo chuỗi lời gọi như đệ quy trực tiếp. Khi điều tra stack trace, cần nhìn cả chu trình giữa nhiều hàm chứ không chỉ tìm một hàm tự gọi chính nó.

### 1.3. Đệ quy không nhất thiết là lỗi

Đệ quy là một công cụ tổ chức thuật toán. Nó hữu ích khi:

- Bài toán có cấu trúc tự đồng dạng hoặc phân rã tự nhiên.
- Cần duyệt cây, cây cú pháp, thư mục lồng nhau hoặc cấu trúc phân cấp.
- Cần mô tả thuật toán chia để trị.
- Logic xử lý mỗi nút phụ thuộc vào kết quả xử lý các nút con.

Rủi ro xuất hiện khi độ sâu không được kiểm soát, điều kiện dừng sai, trạng thái tăng quá nhanh hoặc số lời gọi vượt khả năng tài nguyên của runtime.

## 2. Điều kiện dừng và sự tiến triển

Một lời giải đệ quy cần có **điều kiện dừng** (*base case*) và quy tắc để các lời gọi tiến tới điều kiện đó.

### 2.1. Base case

Base case mô tả trường hợp có thể trả lời trực tiếp mà không cần gọi tiếp. Ví dụ:

- Danh sách không còn phần tử.
- Nút cây không có nút con.
- Giá trị đầu vào đã đạt mốc nhỏ nhất.
- Đồ thị đã hết đỉnh cần thăm trên nhánh hiện tại.
- Khoảng tìm kiếm không còn phần tử.

Nếu base case không bao phủ các trường hợp kết thúc, lời gọi có thể tiếp tục cho tới khi hết tài nguyên.

### 2.2. Measure phải tiến về điểm kết thúc

Ngoài base case, cần một đại lượng đo (*progress measure*) chứng minh mỗi lời gọi con tiến gần hơn tới điểm dừng.

Ví dụ với tổng danh sách, độ dài phần danh sách còn lại giảm một đơn vị sau mỗi lời gọi. Với phép chia đôi khoảng tìm kiếm, kích thước khoảng giảm theo mỗi bước.

```text
sum(list):
    nếu length(list) = 0:
        trả về 0
    nếu không:
        phần_còn_lại = list bỏ phần tử đầu
        đảm bảo length(phần_còn_lại) < length(list)
        trả về first(list) + sum(phần_còn_lại)
```

Một lời gọi chỉ đổi tham số nhưng không làm trạng thái tiến gần điều kiện dừng vẫn có thể lặp mãi. Ví dụ gọi lại cùng giá trị đầu vào mà không thay đổi trạng thái.

### 2.3. Đệ quy trên đồ thị cần theo dõi trạng thái đã thăm

Cấu trúc cây thường không có chu trình theo định nghĩa, nhưng đồ thị tổng quát có thể chứa chu trình. Nếu duyệt đồ thị bằng đệ quy mà không ghi nhận đỉnh đã thăm, chương trình có thể đi theo chu trình mãi.

```text
visit(node):
    nếu node đã nằm trong visited:
        trả về

    thêm node vào visited
    với mỗi neighbor của node:
        visit(neighbor)
```

Tập {T}visited{T} giúp ngăn lặp vô hạn do chu trình, nhưng không tự giới hạn độ sâu của một đường đi rất dài. Một đồ thị có hàng triệu đỉnh theo một chuỗi vẫn có thể tạo độ sâu đệ quy rất lớn.

### 2.4. Checklist kiểm tra tính kết thúc

- Mọi nhánh đều có đường tới base case không?
- Mỗi lời gọi con có làm giảm một đại lượng đo được không?
- Có thể có đầu vào rỗng, âm, sai định dạng hoặc vượt miền không?
- Có chu trình trong cấu trúc dữ liệu không?
- Tập visited hoặc trạng thái đã xử lý có được cập nhật đúng thời điểm không?
- Có nhánh nào vô tình gọi lại với cùng trạng thái không?

## 3. Call stack và stack frame

Trong nhiều môi trường thực thi, các lời gọi hàm được quản lý bằng **call stack** (ngăn xếp lời gọi). Mỗi lần gọi cần lưu một phần trạng thái để khi lời gọi con kết thúc, lời gọi cha có thể tiếp tục đúng vị trí.

Một đơn vị trạng thái cho một lời gọi thường được mô tả là **stack frame** (khung ngăn xếp). Tùy ISA, ABI, compiler và runtime, frame có thể chứa hoặc tham chiếu tới:

- Địa chỉ quay về sau khi hàm được gọi hoàn tất.
- Tham số hoặc vị trí tham chiếu tới tham số.
- Biến cục bộ cần tồn tại qua lời gọi con.
- Thanh ghi cần bảo toàn.
- Thông tin quản lý frame và căn chỉnh stack.
- Dữ liệu phục vụ xử lý ngoại lệ, debug hoặc runtime nếu cần.

Đây là mô hình khái niệm. Không phải mọi biến đều nằm trong frame; compiler có thể giữ chúng trong thanh ghi, loại bỏ hoặc tối ưu frame. Một số runtime lưu frame trên heap hoặc dùng cơ chế quản lý lời gọi khác.

### 3.1. Các frame được xếp chồng

Giả sử A gọi B, B gọi C. Khi C đang chạy, các lời gọi A và B chưa hoàn tất nên trạng thái cần thiết của chúng vẫn phải được giữ lại.

```mermaid
flowchart TB
    C["Frame C: lời gọi hiện tại"]
    B["Frame B: chờ C trả về"]
    A["Frame A: chờ B trả về"]
    C --> B
    B --> A
    A --> S["Các frame cũ hơn / điểm bắt đầu"]
```

Sơ đồ thể hiện quan hệ lồng nhau, không khẳng định hướng tăng/giảm địa chỉ stack giống nhau trên mọi kiến trúc. Khi một lời gọi trả về, frame tương ứng có thể được thu hồi hoặc tái sử dụng, rồi điều khiển quay lại frame gọi.

### 3.2. Chuỗi lời gọi và trả về

```mermaid
sequenceDiagram
    participant A as Lời gọi A
    participant B as Lời gọi B
    participant C as Lời gọi C
    A->>B: call B
    B->>C: call C
    C-->>B: return result C
    B-->>A: return result B
    Note over A: A tiếp tục sau điểm gọi B
```

Ở mức CPU, lệnh gọi và trả về tuân theo ISA và ABI. Runtime hoặc compiler có thể thực hiện thêm công việc như kiểm tra giới hạn, xử lý ngoại lệ, lưu trạng thái hoặc quản lý frame.

### 3.3. Vì sao đệ quy làm tăng độ sâu stack?

Nếu mỗi lời gọi tạo một frame riêng và lời gọi con chưa trả về, các frame cùng tồn tại. Với đệ quy sâu N cấp, có thể có xấp xỉ N frame của cùng một chuỗi đang chờ.

```text
process(4)
  process(3)
    process(2)
      process(1)
        process(0)  <- base case
      return
    return
  return
return
```

Sau base case, các frame được tháo theo thứ tự ngược với thứ tự gọi. Vì vậy, độ sâu đệ quy liên hệ trực tiếp với số lời gọi còn đang hoạt động cùng lúc, không phải tổng số lời gọi đã xảy ra trong toàn bộ chương trình.

## 4. Độ sâu đệ quy không phải tổng số lời gọi

Hai khái niệm thường bị nhầm:

- **Độ sâu đệ quy** (*recursion depth*): số lời gọi lồng nhau tối đa đang hoạt động trên một nhánh.
- **Tổng số lời gọi** (*total calls*): số lần hàm được gọi trong toàn bộ quá trình xử lý.

Một thuật toán có thể tạo rất nhiều lời gọi tuần tự nhưng độ sâu nhỏ. Ngược lại, một thuật toán chỉ có một nhánh gọi nhưng độ sâu tăng theo kích thước đầu vào.

| Mẫu thuật toán | Độ sâu điển hình | Tổng số lời gọi có thể gặp |
| --- | --- | --- |
| Giảm n một đơn vị cho tới 0 | O(n) | O(n) |
| Chia đôi một khoảng mỗi lần | O(log n) | O(log n) nếu chỉ đi một nhánh |
| Duyệt cây cân bằng theo DFS | O(log n) theo chiều cao cây | O(n) nếu thăm mọi nút |
| Duyệt cây lệch thành chuỗi | O(n) theo chiều cao cây | O(n) |
| Đệ quy hai nhánh kiểu Fibonacci ngây thơ | O(n) | Tăng theo cấp số mũ |
| Duyệt đồ thị có visited | Phụ thuộc đường đi sâu nhất | Thường O(V + E) với biểu diễn và thuật toán phù hợp |

Các độ phức tạp trên là mô tả điển hình, phụ thuộc cách cài đặt và cấu trúc đầu vào.

### 4.1. Cây đệ quy hai nhánh

Một lời gọi có thể tạo hai lời gọi con. Tổng số lời gọi có thể lớn dù độ sâu chỉ tăng tuyến tính theo n.

```mermaid
flowchart TD
    A["f(n)"] --> B["f(n-1)"]
    A --> C["f(n-2)"]
    B --> D["f(n-2)"]
    B --> E["f(n-3)"]
    C --> F["f(n-3)"]
    C --> G["f(n-4)"]
```

Trong cây này, độ sâu là số cạnh trên đường từ gốc tới lá sâu nhất; tổng số lời gọi là tổng số nút. Hai đại lượng ảnh hưởng khác nhau tới tài nguyên: số lời gọi ảnh hưởng thời gian, còn số lời gọi đang lồng nhau ảnh hưởng stack nếu mỗi lời gọi cần frame riêng.

### 4.2. Độ sâu còn phụ thuộc kích thước frame

Không phải mọi frame đều chiếm cùng dung lượng. Một hàm có nhiều biến cục bộ lớn, dữ liệu tạm hoặc trạng thái cần bảo toàn có thể cần frame lớn hơn một hàm nhỏ.

Một ước lượng đơn giản:

```text
Stack usage ≈ số frame đang hoạt động × dung lượng trung bình mỗi frame
```

Đây chỉ là phép ước lượng. Thực tế còn có frame của hàm gọi, thư viện, runtime, xử lý ngoại lệ, căn chỉnh, dữ liệu spill và các thành phần khác. Tối ưu hóa compiler có thể thay đổi đáng kể kích thước frame.

## 5. Stack overflow là gì?

**Stack overflow** (tràn ngăn xếp) xảy ra khi việc sử dụng vùng stack vượt giới hạn khả dụng hoặc chạm vào vùng bảo vệ mà hệ thống/runtime thiết lập. Trong môi trường dùng stack máy có giới hạn, nguyên nhân có thể là đệ quy quá sâu, chuỗi lời gọi dài, frame quá lớn hoặc tổ hợp của nhiều yếu tố.

### 5.1. Những nguyên nhân phổ biến

1. **Đệ quy không kết thúc:** base case không tồn tại hoặc không thể đạt tới.
2. **Đệ quy sâu nhưng hợp lệ:** đầu vào có chiều sâu lớn hơn giới hạn stack.
3. **Cấu trúc dữ liệu lệch:** cây kỳ vọng cân bằng nhưng thực tế trở thành chuỗi.
4. **Đệ quy tương hỗ vô tình:** các hàm gọi qua lại mà không tiến triển.
5. **Frame lớn:** mỗi lời gọi giữ nhiều dữ liệu cục bộ hoặc vùng tạm.
6. **Stack ban đầu nhỏ:** luồng hoặc runtime được cấu hình với stack limit thấp.
7. **Nhiều lớp wrapper:** mỗi lời gọi đi qua nhiều hàm phụ trợ làm tăng số frame.

Không nên kết luận mọi stack overflow đều do đệ quy vô hạn. Một thuật toán có điều kiện dừng đúng vẫn có thể vượt giới hạn với đầu vào quá sâu.

### 5.2. Cơ chế phát hiện

Tùy nền tảng, hệ thống có thể dùng guard page, kiểm tra giới hạn stack, ngoại lệ phần cứng hoặc kiểm tra do runtime thực hiện. Khi truy cập vượt vùng được cấp, chương trình có thể nhận lỗi bộ nhớ, ngoại lệ stack overflow hoặc bị kết thúc.

Tên lỗi và cách phục hồi không thống nhất giữa mọi runtime. Một số môi trường cho phép bắt hoặc báo lỗi ở một mức nhất định; một số tình huống stack đã cạn đến mức việc xử lý lỗi cũng không an toàn. Vì vậy, không nên dựa vào việc "bắt lỗi stack overflow rồi tiếp tục" như một chiến lược thiết kế chung.

### 5.3. Sơ đồ khi vượt giới hạn

```mermaid
flowchart TD
    A["Bắt đầu lời gọi"] --> B["Tạo hoặc mở rộng trạng thái frame"]
    B --> C{"Còn stack khả dụng?"}
    C -->|Có| D["Thực thi hàm"]
    D --> E{"Có lời gọi con?"}
    E -->|Có| A
    E -->|Không| F["Trả về và thu hồi frame"]
    C -->|Không| G["Stack limit / guard region bị chạm"]
    G --> H["Runtime hoặc hệ thống báo lỗi"]
    H --> I["Tiến trình/luồng kết thúc hoặc xử lý theo cơ chế nền tảng"]
```

Sơ đồ mô tả một đường đi điển hình. Một số runtime kiểm tra trước khi frame thực sự được tạo; một số dùng cơ chế khác. Hành vi sau lỗi phụ thuộc nền tảng và mức độ cạn stack.

## 6. Đệ quy tương hỗ và chu trình lời gọi

Đệ quy không nhất thiết hiển thị bằng một hàm tự gọi. Chu trình có thể đi qua nhiều thành phần.

Ví dụ:

```text
handle_request()
    -> validate_request()
        -> normalize_data()
            -> handle_request()
```

Nếu trạng thái không thay đổi theo hướng kết thúc, chu trình này tạo đệ quy gián tiếp. Stack trace có thể hiển thị nhiều hàm lặp lại, khiến nguyên nhân khó nhận ra nếu chỉ xem hàm ở đầu chuỗi.

### 6.1. Phân tích call graph

**Call graph** là đồ thị mô tả hàm hoặc thành phần nào có thể gọi thành phần nào. Một chu trình trong call graph chỉ ra khả năng gọi vòng, nhưng không tự chứng minh có lỗi: chu trình có thể được điều khiển bởi điều kiện kết thúc hợp lệ.

Cần kết hợp call graph với trạng thái và điều kiện gọi:

- Có thay đổi dữ liệu đầu vào hoặc trạng thái không?
- Có giảm measure tiến triển không?
- Có giới hạn số lần lặp hoặc điều kiện thoát không?
- Chu trình có xảy ra trong mọi đường đi hay chỉ một số trường hợp?
- Có thể chuyển chu trình thành vòng lặp tường minh không?

### 6.2. Đệ quy trên cấu trúc lồng nhau không tin cậy

Dữ liệu từ bên ngoài có thể có độ sâu lồng nhau rất lớn: JSON, XML, biểu thức, cây cú pháp, thư mục hoặc thông điệp lồng nhau. Một bộ phân tích dùng đệ quy có thể gặp stack overflow với dữ liệu được tạo có chủ đích hoặc vô tình quá sâu.

Với dữ liệu không tin cậy, cần cân nhắc:
- Giới hạn độ sâu lồng nhau.
- Giới hạn tổng kích thước và số nút.
- Phát hiện chu trình nếu cấu trúc có tham chiếu vòng.
- Chuyển sang thuật toán lặp với stack tường minh.
- Trả lỗi đầu vào vượt giới hạn thay vì tiếp tục tiêu thụ tài nguyên.

## 7. Tail recursion và tối ưu hóa lời gọi đuôi

**Tail call** (lời gọi đuôi) là lời gọi mà sau khi lời gọi con trả về, hàm hiện tại không còn công việc nào cần thực hiện ngoài việc chuyển kết quả về cho caller. **Tail recursion** là trường hợp lời gọi đuôi gọi lại chính hàm đó.

Ví dụ:

```text
sum_tail(items, accumulator):
    nếu items rỗng:
        trả về accumulator
    ngược lại:
        trả về sum_tail(rest(items), accumulator + first(items))
```

Lời gọi đệ quy là thao tác cuối cùng trong nhánh đó. Một runtime/compiler có thể tối ưu thành chuyển điều khiển mà không cần giữ thêm một frame mới cho mỗi bước, thường được gọi là **tail-call optimization (TCO)** hoặc **tail-call elimination**.

### 7.1. Tail recursion không tự động đồng nghĩa stack không tăng

Cần phân biệt:

- **Có cấu trúc lời gọi đuôi:** lời gọi con là hành động cuối cùng theo ngữ nghĩa.
- **Có tối ưu TCO:** compiler/runtime thực sự loại bỏ hoặc tái sử dụng frame.
- **Có bảo đảm của nền tảng:** đặc tả hoặc hợp đồng thực thi bảo đảm tối ưu trong trường hợp tương ứng.

Không phải mọi ngôn ngữ, compiler, chế độ build hoặc runtime đều bảo đảm TCO. Một chương trình nhìn như tail-recursive vẫn có thể dùng stack tăng theo độ sâu. Khi cần giới hạn stack, phải dựa vào bảo đảm thực tế của môi trường, không dựa vào hình thức mã.

### 7.2. Chuyển lời gọi đuôi thành vòng lặp

Một cách tương đương về ý tưởng là cập nhật trạng thái rồi lặp:

```text
sum_iterative(items):
    accumulator = 0
    while items không rỗng:
        accumulator = accumulator + first(items)
        items = rest(items)
    trả về accumulator
```

Vòng lặp không cần tạo một frame lời gọi mới cho mỗi phần tử. Nó vẫn cần lưu trạng thái biến hiện tại, nhưng stack call thường không tăng theo số bước lặp.

### 7.3. Khi nào tail recursion hữu ích?

- Khi thuật toán có thể biểu diễn bằng trạng thái tích lũy.
- Khi môi trường có TCO được bảo đảm hoặc đã kiểm chứng.
- Khi muốn biểu đạt quá trình đệ quy nhưng giữ mức sử dụng stack ổn định.
- Khi cấu trúc dữ liệu cho phép tiến triển tuần tự.

Nếu không có TCO, chuyển sang vòng lặp có thể dễ dự đoán tài nguyên hơn.

## 8. Các cách tránh tràn ngăn xếp

Không có một cách duy nhất cho mọi bài toán. Hãy chọn theo cấu trúc thuật toán, giới hạn dữ liệu và hợp đồng runtime.

| Cách tiếp cận | Ý tưởng | Phù hợp khi | Đánh đổi |
| --- | --- | --- | --- |
| Chuyển sang vòng lặp | Thay lời gọi lặp bằng trạng thái cập nhật trong loop. | Bài toán có tiến triển tuần tự hoặc tail recursion. | Có thể làm code dài hơn nếu trạng thái điều khiển phức tạp. |
| Stack tường minh | Tự quản lý danh sách trạng thái cần xử lý trong heap hoặc cấu trúc khác. | Duyệt cây/đồ thị sâu, DFS, parser. | Phải quản lý push/pop và thứ tự xử lý đúng. |
| Queue / BFS | Dùng hàng đợi cho duyệt theo lớp. | Cần duyệt theo chiều rộng hoặc tìm đường đi ngắn trên đồ thị không trọng số. | Có thể tiêu thụ nhiều bộ nhớ nếu frontier rộng. |
| Chia nhỏ công việc | Chặn độ sâu hoặc xử lý theo từng phần. | Dữ liệu lớn, công việc có thể chia batch. | Cần lưu trạng thái tiếp tục và xử lý ranh giới phần. |
| Memoization / dynamic programming | Lưu kết quả bài toán con đã tính. | Nhiều nhánh lặp lại cùng trạng thái. | Giảm công việc lặp nhưng không tự giảm độ sâu của nhánh sâu. |
| Giới hạn độ sâu | Từ chối hoặc dừng khi đạt giới hạn được công bố. | Dữ liệu bên ngoài hoặc cấu trúc lồng nhau không tin cậy. | Cần định nghĩa cách báo lỗi và giới hạn phù hợp. |
| Tăng stack limit | Cấp thêm dung lượng stack nếu nền tảng hỗ trợ. | Độ sâu hợp lệ đã biết và mức dùng có thể dự toán. | Không giải quyết đệ quy vô hạn; có thể tăng tổng bộ nhớ tiêu thụ. |

### 8.1. Dùng stack tường minh để duyệt cây

Thay vì để runtime lưu các lời gọi đệ quy, chương trình tự quản lý các nút cần thăm:

```text
visit_tree_iterative(root):
    nếu root không tồn tại:
        trả về

    stack = [root]
    while stack không rỗng:
        node = pop(stack)
        xử lý(node)
        với mỗi child của node:
            push(stack, child)
```

Cách này vẫn dùng bộ nhớ để lưu trạng thái chưa xử lý, nhưng phần lớn có thể nằm trong heap hoặc cấu trúc do ứng dụng quản lý, cho phép kiểm soát giới hạn và báo lỗi rõ hơn. Nó không làm bài toán hết tốn bộ nhớ; chỉ chuyển nơi quản lý trạng thái.

### 8.2. Duyệt đồ thị bằng stack tường minh

```text
depth_first_search(start):
    visited = set()
    stack = [start]

    while stack không rỗng:
        node = pop(stack)
        nếu node trong visited:
            tiếp tục

        thêm node vào visited
        xử lý(node)

        với mỗi neighbor của node:
            nếu neighbor chưa trong visited:
                push(stack, neighbor)
```

Với đồ thị lớn, cấu trúc visited và stack vẫn cần giới hạn tài nguyên. Một số thuật toán cần lưu cả trạng thái đang duyệt của từng nút, không chỉ danh sách nút chờ. Phải bảo đảm thuật toán lặp giữ đúng thứ tự và ngữ nghĩa cần thiết.

### 8.3. Memoization không giải quyết mọi stack overflow

Memoization tránh tính lại kết quả của cùng trạng thái, có thể giảm mạnh tổng số lời gọi và thời gian. Nhưng nếu một nhánh vẫn phải đi sâu N bước trước khi đạt base case, độ sâu call stack có thể vẫn là O(N).

Ví dụ, lưu kết quả các trạng thái Fibonacci đã tính giúp tránh cây lời gọi bùng nổ, nhưng cách triển khai memoized đệ quy vẫn có thể tạo chuỗi lời gọi sâu tuyến tính. Với N rất lớn, cần xem xét vòng lặp hoặc phương pháp khác.

## 9. Quản lý giới hạn stack trong runtime

Stack thường được cấp theo luồng hoặc theo đơn vị thực thi mà runtime quản lý. Dung lượng và cách mở rộng phụ thuộc hệ điều hành, cấu hình tạo luồng, ABI và runtime.

### 9.1. Stack của từng luồng

Trong hệ thống có native thread, mỗi luồng thường có stack riêng. Vì vậy, một chương trình có nhiều luồng không chỉ cần tính đến stack của luồng chính mà còn cần xét tổng ngân sách bộ nhớ dành cho các stack.

Ví dụ, nếu mỗi luồng được cấp stack có giới hạn lớn và tiến trình tạo rất nhiều luồng, tổng bộ nhớ dành cho stack có thể đáng kể ngay cả khi từng luồng chưa dùng hết dung lượng. Các runtime có thể dùng stack nhỏ hơn, stack tăng theo nhu cầu hoặc cơ chế coroutine riêng.

### 9.2. Stack guard và giới hạn

Hệ điều hành hoặc runtime có thể thiết lập vùng bảo vệ để phát hiện truy cập vượt giới hạn. Một số hệ thống cấp stack theo vùng ảo và chỉ cam kết trang vật lý khi sử dụng. Tuy nhiên, không nên giả định stack có thể mở rộng vô hạn hoặc luôn tăng tự động.

Cần biết:
- Stack limit được đặt ở đâu và bởi ai?
- Mỗi luồng có cấu hình riêng không?
- Runtime có guard page hoặc kiểm tra độ sâu không?
- Khi vượt giới hạn, lỗi được báo ở cấp nào?
- Cơ chế xử lý lỗi có đủ stack để chạy không?
- Tổng số luồng và stack có nằm trong ngân sách bộ nhớ không?

### 9.3. Giới hạn độ sâu ở cấp ứng dụng

Với dữ liệu lồng nhau, một parser hoặc bộ xử lý có thể đặt giới hạn độ sâu tối đa. Khi vượt giới hạn, nó trả lỗi có thể hiểu được thay vì tiếp tục đệ quy tới khi runtime cạn stack.

Ví dụ hợp đồng:

```text
max_nesting_depth = 256

parse(node, depth):
    nếu depth > max_nesting_depth:
        trả lỗi "input nesting too deep"
    ...
```

Con số 256 chỉ là ví dụ. Giới hạn thực tế cần dựa trên kích thước frame, stack budget, dữ liệu hợp lệ và mức độ an toàn mong muốn. Nếu dùng nhiều luồng hoặc nhiều lớp gọi, cần dự trù stack cho cả phần gọi bên ngoài parser.

## 10. Hiệu năng và khả năng dự đoán

Đệ quy không tự động chậm hơn vòng lặp, và vòng lặp không luôn nhanh hơn đệ quy. Chi phí phụ thuộc compiler, runtime, cách tối ưu, kích thước frame, cache, thuật toán và dữ liệu.

### 10.1. Chi phí lời gọi

Mỗi lời gọi có thể cần lưu/khôi phục trạng thái, thiết lập frame, truyền tham số và điều khiển luồng. Compiler có thể inline, tối ưu hoặc loại bỏ một số chi phí. Một số runtime có thể dùng frame quản lý riêng.

Vì vậy, không nên lấy số lượng lời gọi trong mã nguồn để kết luận trực tiếp số thao tác máy hoặc thời gian chạy.

### 10.2. Đệ quy có thể làm rõ thuật toán

Với cây, cấu trúc phân cấp hoặc chia để trị, đệ quy có thể phản ánh trực tiếp cấu trúc dữ liệu và giúp giảm lỗi quản lý trạng thái thủ công. Đổi lại, cần đánh giá độ sâu tối đa và tài nguyên stack.

### 10.3. Vòng lặp có thể dễ kiểm soát tài nguyên hơn

Vòng lặp thường có số frame ổn định theo số hàm bao quanh, không tăng theo số vòng lặp. Nếu trạng thái cần lưu phức tạp, chương trình vẫn phải giữ nó trong biến hoặc cấu trúc dữ liệu; nhưng có thể đặt giới hạn, quan sát và xử lý trạng thái đó rõ ràng hơn.

## 11. Phân tích một ví dụ: duyệt cấu trúc lồng nhau

Giả sử hệ thống nhận một cây biểu diễn thư mục hoặc tài liệu lồng nhau. Mỗi nút có thể chứa nhiều nút con. Ta muốn tính tổng số nút.

### 11.1. Cách đệ quy

```text
count_nodes(node):
    nếu node không tồn tại:
        trả về 0

    total = 1
    với mỗi child trong node.children:
        total = total + count_nodes(child)

    trả về total
```

Cách này ngắn gọn. Độ sâu stack phụ thuộc chiều cao cây. Với cây cân bằng, chiều cao có thể tăng theo logarit số nút; với cây lệch thành chuỗi, chiều cao có thể tăng tuyến tính theo số nút.

### 11.2. Cách lặp với stack tường minh

```text
count_nodes_iterative(root):
    nếu root không tồn tại:
        trả về 0

    pending = [root]
    total = 0

    while pending không rỗng:
        node = pop(pending)
        total = total + 1
        với mỗi child trong node.children:
            push(pending, child)

    trả về total
```

Cả hai cách có thể thăm mỗi nút một lần, nhưng dùng tài nguyên khác nhau:
- Đệ quy dùng call stack của runtime cho đường đi sâu.
- Cách lặp dùng cấu trúc pending do chương trình quản lý.
- Nếu cây rất rộng, pending có thể lớn; nếu cây rất sâu, call stack có thể lớn.
- Cần thêm visited nếu cấu trúc thật là đồ thị có chu trình hoặc nhiều đường dẫn tới cùng nút.

### 11.3. So sánh theo hình dạng đầu vào

| Cấu trúc | Độ sâu đệ quy có thể gặp | Rủi ro nổi bật |
| --- | --- | --- |
| Cây cân bằng | Thường thấp hơn, xấp xỉ chiều cao cây. | Tổng số nút lớn nhưng độ sâu có thể vừa phải. |
| Cây lệch | Có thể gần bằng số nút. | Stack tăng tuyến tính. |
| Cây rất rộng, nông | Độ sâu thấp. | Cấu trúc pending/queue hoặc tổng bộ nhớ có thể lớn. |
| Đồ thị có chu trình | Có thể không kết thúc nếu thiếu visited. | Đệ quy lặp qua chu trình; tăng độ sâu không giới hạn. |
| Dữ liệu lồng nhau do bên ngoài cung cấp | Phụ thuộc độ sâu đầu vào. | Kẻ gửi dữ liệu có thể tạo cấu trúc sâu bất thường. |

## 12. Kiểm thử và quan sát độ sâu

Một bài kiểm thử chỉ dùng đầu vào nhỏ thường không phát hiện vấn đề độ sâu. Cần kiểm tra cả trường hợp biên và dữ liệu có hình dạng bất lợi.

### 12.1. Các ca kiểm thử quan trọng

| Ca kiểm thử | Mục tiêu |
| --- | --- |
| Đầu vào rỗng hoặc một nút | Kiểm tra base case. |
| Độ sâu tăng dần | Tìm ngưỡng bắt đầu chậm hoặc lỗi. |
| Cấu trúc cân bằng | Đo hành vi với chiều cao thấp. |
| Cấu trúc lệch thành chuỗi | Kiểm tra độ sâu tối đa. |
| Cấu trúc có chu trình | Xác minh visited hoặc điều kiện phát hiện vòng. |
| Đầu vào sai hoặc thiếu nút con | Kiểm tra nhánh lỗi và tiến triển. |
| Nhiều luồng cùng thực hiện | Đánh giá stack theo luồng và tổng ngân sách bộ nhớ. |
| Hủy tác vụ khi đang đệ quy | Xác minh cleanup và trạng thái tài nguyên theo runtime. |

### 12.2. Quan sát khi chạy

Có thể theo dõi:
- Độ sâu tối đa đã quan sát.
- Kích thước đầu vào và hình dạng cấu trúc.
- Số lời gọi tổng cộng.
- Thời gian thực thi và số lần lặp lại trạng thái.
- Mức sử dụng stack nếu nền tảng cung cấp số liệu đáng tin cậy.
- Stack trace khi lỗi xảy ra.
- Thread ID hoặc task ID để xác định stack nào bị ảnh hưởng.

Không phải runtime nào cũng cung cấp bộ đếm độ sâu hoặc số liệu stack chính xác. Có thể thêm bộ đếm trong ứng dụng hoặc công cụ profiling, nhưng phải tính tới chi phí quan sát và không ghi dữ liệu nhạy cảm vào log.

### 12.3. Cách đặt giới hạn có trách nhiệm

Một giới hạn tốt nên:
1. Dựa trên cấu trúc dữ liệu hợp lệ của bài toán.
2. Có biên an toàn so với stack budget của môi trường.
3. Được kiểm tra trước khi tiếp tục đệ quy sâu hơn.
4. Báo lỗi đầu vào hoặc trạng thái có thể xử lý.
5. Được kiểm thử trên cấu hình triển khai, không chỉ máy phát triển.
6. Được xem xét lại khi thay đổi compiler, runtime, kiến trúc hoặc số luồng.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Đệ quy luôn tạo lỗi stack overflow." | Đệ quy hữu ích nếu độ sâu được kiểm soát và tài nguyên đủ. |
| "Có base case là chắc chắn kết thúc." | Mỗi nhánh phải có đường tiến tới base case; trạng thái có thể không bao giờ tiến triển. |
| "Độ sâu đệ quy bằng tổng số lời gọi." | Độ sâu là số lời gọi lồng nhau tối đa; tổng số lời gọi có thể lớn hơn rất nhiều. |
| "Memoization loại bỏ nguy cơ stack overflow." | Memoization giảm tính toán lặp nhưng không nhất thiết giảm độ sâu của nhánh. |
| "Tail recursion luôn không tốn stack." | Chỉ khi runtime/compiler thực hiện hoặc bảo đảm tối ưu lời gọi đuôi. |
| "Tăng stack limit giải quyết đệ quy vô hạn." | Nó chỉ tăng ngân sách; chuỗi không kết thúc vẫn cạn tài nguyên. |
| "Chỉ luồng chính mới có stack." | Native thread thường có stack riêng; nhiều luồng có thể cùng tiêu thụ ngân sách bộ nhớ. |
| "Chuyển sang stack tường minh làm hết tốn bộ nhớ." | Trạng thái vẫn phải lưu; chỉ chuyển nơi quản lý, thường từ call stack sang cấu trúc dữ liệu. |
| "Cây luôn an toàn để duyệt đệ quy." | Cây lệch có thể rất sâu; cấu trúc dữ liệu thật còn có thể chứa chu trình hoặc tham chiếu chia sẻ. |
| "Stack overflow luôn bắt được và phục hồi được." | Cơ chế báo lỗi và khả năng phục hồi phụ thuộc runtime; stack cạn có thể khiến xử lý lỗi không an toàn. |

## 14. Bài tập tự kiểm tra

### Bài 1. Điều kiện dừng

Một hàm nhận số nguyên n và gọi lại chính nó với n không đổi. Hàm có base case khi n bằng 0.

- Với đầu vào n khác 0, điều gì xảy ra?
- Cần thay đổi measure nào để lời gọi tiến tới base case?

**Gợi ý:** Tham số không thay đổi nên base case không đạt được. Cần giảm hoặc biến đổi trạng thái theo quy tắc đảm bảo tiến triển.

### Bài 2. Độ sâu và tổng số lời gọi

Một thuật toán duyệt cây nhị phân có N nút.

- Nếu cây cân bằng, độ sâu tối đa có xu hướng như thế nào?
- Nếu cây lệch thành chuỗi, độ sâu có thể đạt bao nhiêu?
- Tổng số nút được thăm trong cả hai trường hợp là bao nhiêu nếu duyệt toàn bộ?

**Gợi ý:** Chiều cao cây cân bằng thường O(log N), cây lệch có thể O(N); nếu thăm mỗi nút một lần, tổng số lần xử lý là O(N).

### Bài 3. Tail recursion

Một hàm gọi lại chính nó rồi sau khi lời gọi trả về còn cộng thêm 1 vào kết quả.

- Lời gọi đó có phải tail call không?
- Nếu chuyển phép cộng vào accumulator, cấu trúc có thể thay đổi thế nào?
- Vì sao vẫn cần kiểm tra TCO của runtime?

**Gợi ý:** Sau lời gọi vẫn còn phép cộng nên đó không phải lời gọi đuôi. Có thể truyền accumulator để lời gọi là thao tác cuối; nhưng stack chỉ không tăng nếu môi trường tối ưu hoặc bảo đảm TCO.

### Bài 4. Duyệt đồ thị

Một đồ thị có chu trình A → B → C → A. Hàm visit gọi đệ quy mọi neighbor.

- Vì sao có thể lặp vô hạn?
- Thêm visited ở thời điểm nào?
- Visited có giải quyết mọi rủi ro stack không?

**Gợi ý:** Ghi nhận nút đã thăm trước khi đi sâu vào neighbor để ngăn quay lại nút đang xử lý. Đường đi rất dài vẫn có thể tạo độ sâu lớn.

### Bài 5. Chuyển sang vòng lặp

Một thuật toán đệ quy đi qua danh sách một phần tử mỗi lần. Hãy viết cách lặp giữ cùng kết quả và so sánh cách lưu trạng thái.

**Gợi ý:** Dùng biến chỉ vị trí hiện tại hoặc danh sách còn lại cùng accumulator. Vòng lặp thường dùng số frame ổn định thay vì tạo frame cho từng phần tử.

### Bài 6. Giới hạn dữ liệu bên ngoài

Một dịch vụ nhận tài liệu lồng nhau. Tài liệu hợp lệ có thể sâu 100 cấp, nhưng một đầu vào gửi tới sâu 100.000 cấp.

- Những rủi ro runtime nào có thể xuất hiện?
- Nên giới hạn theo độ sâu, kích thước hay cả hai?
- Khi vượt giới hạn, dịch vụ nên thể hiện kết quả ra sao?

**Gợi ý:** Có thể vượt stack, tốn CPU/bộ nhớ hoặc bị khai thác từ chối dịch vụ. Cần giới hạn độ sâu và tổng kích thước/số nút phù hợp, trả lỗi đầu vào vượt giới hạn theo hợp đồng.

## Ghi nhớ

- Đệ quy là một cách tổ chức chuỗi lời gọi; **base case và tiến triển trạng thái** quyết định khả năng kết thúc.
- Call stack giữ trạng thái các lời gọi đang chờ; stack frame có thể chứa địa chỉ quay về, tham số, dữ liệu cục bộ và trạng thái cần bảo toàn.
- **Độ sâu lời gọi** quyết định số frame có thể đồng thời tồn tại; tổng số lời gọi chủ yếu phản ánh lượng công việc và thời gian.
- Stack overflow có thể đến từ đệ quy vô hạn, dữ liệu quá sâu, cấu trúc lệch, frame lớn hoặc stack budget nhỏ.
- Tail recursion chỉ giảm stack nếu compiler/runtime thực sự thực hiện hoặc bảo đảm tối ưu lời gọi đuôi.
- Vòng lặp, stack tường minh, queue, giới hạn độ sâu và chia nhỏ công việc là những cách thay thế hoặc kiểm soát rủi ro.
- Memoization giảm tính toán lặp nhưng không tự loại bỏ độ sâu của một nhánh đệ quy.
- Khi xử lý dữ liệu không tin cậy, cần giới hạn độ sâu và kích thước, kiểm thử cấu trúc bất lợi và báo lỗi có thể xử lý.
- Những nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
