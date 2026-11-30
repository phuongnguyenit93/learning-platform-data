# Trừu tượng hóa: giữ thông tin cần thiết và bỏ chi tiết không liên quan

Trong tư duy tính toán (*computational thinking*), **trừu tượng hóa** (*abstraction*) là quá trình xây dựng một cách biểu diễn đơn giản hơn của đối tượng, tình huống hoặc hệ thống, sao cho cách biểu diễn ấy vẫn giữ đủ thông tin để giải quyết **một bài toán đã xác định**. Ta chủ động bỏ qua những chi tiết không ảnh hưởng đến câu trả lời cần tìm.

Đây là năng lực nền tảng của khoa học máy tính: từ bản đồ thành đồ thị, từ một đơn hàng thành các trường dữ liệu, từ thiết bị lưu trữ thành thao tác đọc/ghi tệp, hay từ mạng máy tính phức tạp thành một yêu cầu HTTP. Nhờ trừu tượng hóa, ta có thể tập trung vào quy tắc, cấu trúc dữ liệu và thuật toán mà không phải xử lý mọi chi tiết vật lý cùng lúc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một chi tiết chỉ được xem là «không liên quan» khi đã biết mục tiêu và ràng buộc của bài toán.
2. Chuyển một tình huống thực tế thành mô hình gồm dữ liệu, quan hệ, thao tác và các giả định rõ ràng.
3. Áp dụng mô hình đồ thị để tìm đường đi ít chặng nhất, đồng thời nhận ra lúc nào mô hình đó không còn phù hợp.
4. Phân biệt trừu tượng hóa với phân rã vấn đề, nhận dạng mẫu, khái quát hóa và che giấu chi tiết triển khai.
5. Kiểm tra mô hình bằng phản ví dụ, trường hợp biên và các yêu cầu mới trước khi dùng trong chương trình thực tế.

## 1. «Cần thiết» phụ thuộc vào câu hỏi đang giải

Hãy xem một bản đồ tàu điện. Một bản đồ phục vụ tìm tuyến thường thể hiện **ga**, **các ga nối với nhau** và **điểm chuyển tuyến**. Nó có thể bỏ qua độ cong thực tế của đường ray, hình dạng tòa nhà và kích thước chính xác của công viên. Những chi tiết ấy tồn tại, nhưng không cần thiết để trả lời câu hỏi «đi qua những ga nào?».

Tuy nhiên, cùng một thành phố sẽ cần những mô hình khác nhau:

| Câu hỏi cần trả lời | Thông tin cần giữ | Có thể bỏ qua trong phạm vi câu hỏi |
| --- | --- | --- |
| Đi từ ga A đến ga B qua **ít chặng nhất**? | Danh sách ga và kết nối giữa các ga | Màu sơn nhà ga, thời tiết, khoảng cách thực tế nếu mỗi chặng được tính như nhau |
| Đi từ A đến B **nhanh nhất**? | Kết nối, thời gian từng chặng, thời gian chờ/chuyển tuyến khi có ảnh hưởng | Màu ghế, kiểu trang trí nhà ga |
| Có tuyến **tiếp cận được bằng xe lăn** không? | Kết nối, thang máy/lối tiếp cận, hạn chế tại từng ga hoặc chặng | Quảng cáo trên tàu |
| Mô phỏng **năng lượng tiêu thụ** của tàu? | Quãng đường, độ dốc, khối lượng, tốc độ, đặc tính động cơ | Số thứ tự ga trên biển chỉ dẫn nếu không ảnh hưởng mô phỏng |

Điểm mấu chốt: **không có một mô hình trừu tượng duy nhất tốt cho mọi mục đích**. Thông tin bị bỏ đi khi giải câu hỏi này có thể là điều kiện quyết định khi giải câu hỏi khác.

### Bản chất của mô hình

Có thể hình dung quá trình như sau:

```mermaid
flowchart TD
    A["Tình huống thực tế với nhiều chi tiết"] --> B["Xác định câu hỏi và ràng buộc"]
    B --> C["Chọn dữ liệu, quan hệ và quy tắc cần giữ"]
    C --> D["Tạo mô hình trừu tượng"]
    D --> E["Chạy thuật toán hoặc suy luận"]
    E --> F{"Kết quả có đáp ứng yêu cầu?"}
    F -- "Có" --> G["Sử dụng và nêu rõ giả định"]
    F -- "Không" --> B
```

Một mô hình tốt cần cân bằng hai yêu cầu:

- **Đơn giản để sử dụng:** loại bỏ chi tiết gây nhiễu, giảm khối lượng dữ liệu và độ phức tạp của cách giải.
- **Đủ chính xác cho mục tiêu:** vẫn bảo toàn các yếu tố có thể làm thay đổi kết quả đúng.

Không nên nhầm *trừu tượng hóa* với *làm sơ sài*. Nếu bỏ một điều kiện làm kết quả sai thì đó là một mô hình thiếu thông tin, cho dù mô hình rất gọn.

## 2. Quy trình trừu tượng hóa một bài toán

### Bước 1: Viết rõ đầu vào, đầu ra và điều kiện

Trước khi nghĩ đến lớp đối tượng, bảng dữ liệu hay thuật toán, hãy trả lời:

- **Đầu vào:** chương trình nhận được những gì?
- **Đầu ra:** chương trình phải quyết định, tính toán hoặc trả về điều gì?
- **Ràng buộc:** điều kiện nào khiến một kết quả được xem là hợp lệ?
- **Phạm vi:** giả định nào đang đúng, và trường hợp nào chưa được hỗ trợ?

Ví dụ: «Cho hai ga A và F cùng danh sách các ga nối trực tiếp; hãy tìm một đường đi có ít chặng nhất. Mỗi kết nối được tính là một chặng và các kết nối đã cung cấp đều sử dụng được.» Đây là đề bài cụ thể hơn «tìm tuyến đường tốt nhất», vì «tốt nhất» chưa có tiêu chí đo lường.

### Bước 2: Phân loại thông tin

Liệt kê các yếu tố của tình huống thực, sau đó đánh giá chúng theo mục tiêu:

- **Bắt buộc:** bỏ đi sẽ khiến chương trình không phân biệt được những trường hợp cần trả lời khác nhau.
- **Có điều kiện:** chỉ cần khi một giả định thay đổi, chẳng hạn muốn tối ưu thời gian thay vì số chặng.
- **Chưa liên quan:** không tác động đến đầu ra trong phạm vi đã định.

Phải xem xét cả các **quan hệ** và **quy tắc**, không chỉ tên thuộc tính. Ví dụ, biết tên các ga nhưng không biết ga nào nối với ga nào thì vẫn chưa đủ để tìm đường.

### Bước 3: Chọn hình thức biểu diễn

Cùng một vấn đề có thể mô tả bằng:

| Dạng biểu diễn | Khi nào hữu ích | Ví dụ |
| --- | --- | --- |
| Thuộc tính/bản ghi | Một đối tượng có các đặc điểm xác định | Đơn hàng có mã, trạng thái, tổng tiền |
| Tập hợp | Quan tâm một phần tử có thuộc nhóm hay không | Tập mã học viên đã đăng ký |
| Bảng/quan hệ | Cần lọc, nối, cập nhật nhiều bản ghi | Bảng học viên, lớp học, lượt đăng ký |
| Đồ thị | Quan tâm kết nối và đường đi | Mạng ga, mạng máy tính, quan hệ phụ thuộc |
| Máy trạng thái | Quan tâm các trạng thái và chuyển đổi hợp lệ | Đơn hàng: mới → xác nhận → giao → hoàn tất |
| Giao diện/hàm | Quan tâm thao tác và kết quả, tạm che cách thực hiện | `lay_so_du(tai_khoan)` trả về số dư |

Không cần dùng mô hình phức tạp hơn nhu cầu. Ngược lại, một danh sách phẳng có thể quá nghèo nếu quan hệ giữa các phần tử mới là điều cần giải quyết.

### Bước 4: Ghi giả định và kiểm tra bằng phản ví dụ

Hỏi: «Có hai tình huống thực tế nào trông giống nhau trong mô hình này nhưng đòi hỏi hai kết quả khác nhau không?». Nếu có, ta đã bỏ qua ít nhất một thông tin cần thiết.

Đối với bài toán tìm đường, hai tuyến cùng có ba chặng nhưng một tuyến mất 12 phút và tuyến kia mất 45 phút. Mô hình chỉ lưu kết nối vẫn đủ để tối ưu **số chặng**, nhưng không đủ để tối ưu **thời gian**. Khi yêu cầu đổi, ta phải bổ sung thời gian đi và có thể cả thời gian chờ.

## 3. Ví dụ xuyên suốt: từ mạng ga đến đồ thị và thuật toán

### 3.1. Bỏ chi tiết vật lý, giữ quan hệ kết nối

Giả sử mạng có sáu ga A, B, C, D, E, F với các kết nối hai chiều:

```text
A ── B ── D ── F
│         │    │
└── C ── E ────┘
```

Ở bài toán **ít chặng nhất**, ta biểu diễn:

- Mỗi ga là một **đỉnh** (*vertex*).
- Mỗi kết nối trực tiếp là một **cạnh** (*edge*).
- Mọi cạnh có cùng chi phí một chặng; chưa cần trọng số thời gian.
- Một đường đi là dãy ga mà mỗi cặp ga liên tiếp có kết nối hợp lệ.

Mô hình này là **đồ thị vô hướng, không trọng số**. Nếu có đường một chiều, ta cần dùng đồ thị có hướng. Nếu có chi phí khác nhau, ta cần đồ thị có trọng số. Đó đều là các quyết định mô hình hóa xuất phát từ yêu cầu thực tế.

### 3.2. Biểu diễn thành dữ liệu mà chương trình xử lý được

Danh sách kề (*adjacency list*) lưu, với mỗi ga, các ga có kết nối trực tiếp với nó:

```python
mang_ga = {
    "A": ["B", "C"],
    "B": ["A", "D"],
    "C": ["A", "E"],
    "D": ["B", "E", "F"],
    "E": ["C", "D", "F"],
    "F": ["D", "E"],
}
```

Không có tọa độ địa lý hay hình ảnh nhà ga trong cấu trúc này: chúng không cần thiết để tìm số chặng ít nhất theo giả định đã nêu. Mỗi ga xuất hiện như một khóa và mọi ga được liệt kê ở danh sách kề đều có khóa tương ứng.

### 3.3. Giải bài toán bằng duyệt theo chiều rộng

Vì tất cả các chặng có cùng chi phí, **BFS** (*breadth-first search*, duyệt theo chiều rộng) sẽ tìm được một đường đi có số cạnh ít nhất nếu đường đi tồn tại.

```python
from collections import deque


def duong_it_chang(
    mang: dict[str, list[str]], bat_dau: str, dich: str
) -> list[str] | None:
    """Trả về một đường ít chặng nhất, hoặc None nếu không có đường."""
    if bat_dau not in mang or dich not in mang:
        return None

    hang_doi = deque([bat_dau])
    truoc: dict[str, str | None] = {bat_dau: None}

    while hang_doi:
        hien_tai = hang_doi.popleft()

        if hien_tai == dich:
            ket_qua = []
            while hien_tai is not None:
                ket_qua.append(hien_tai)
                hien_tai = truoc[hien_tai]
            return ket_qua[::-1]

        for ga_ke in mang[hien_tai]:
            if ga_ke not in truoc:
                truoc[ga_ke] = hien_tai
                hang_doi.append(ga_ke)

    return None


print(duong_it_chang(mang_ga, "A", "F"))
# ['A', 'B', 'D', 'F']

print(duong_it_chang(mang_ga, "A", "A"))
# ['A']
```

**Vì sao BFS đúng cho mô hình này?** Hàng đợi xử lý các ga theo số chặng tăng dần tính từ ga bắt đầu: trước hết là các ga cách một chặng, sau đó hai chặng, rồi ba chặng. Lần đầu đến được đích, không thể tồn tại đường khác có ít chặng hơn mà chưa được xét. Bảng `truoc` ghi lại ga ngay trước để dựng lại tuyến đường.

Với `V` đỉnh và `E` cạnh, BFS trên danh sách kề chạy trong **`O(V + E)` thời gian** và dùng **`O(V)` bộ nhớ phụ** cho hàng đợi và bảng đã thăm/cha; bản thân danh sách kề chiếm `O(V + E)` bộ nhớ. Đây là lợi ích của việc giữ đúng cấu trúc liên quan: ta có thể dùng một thuật toán đồ thị đã biết thay vì lập trình theo hình ảnh bản đồ thực.

### 3.4. Khi nào trừu tượng hóa này không còn phù hợp?

| Yêu cầu thay đổi | Vì sao mô hình cũ thiếu | Điều cần bổ sung hoặc thay đổi |
| --- | --- | --- |
| Đi nhanh nhất | Một chặng có thể mất nhiều thời gian hơn chặng khác | Thời gian đi, thời gian chuyển/chờ; thuật toán đường đi ngắn nhất theo trọng số phù hợp, như Dijkstra khi trọng số không âm |
| Không đi qua ga đang đóng | Mô hình coi mọi ga đều khả dụng | Trạng thái đóng/mở của ga hoặc cạnh tại thời điểm truy vấn |
| Hỗ trợ xe lăn | Không phải mọi chuyển tuyến đều tiếp cận được | Dữ liệu tiếp cận tại ga và kết nối; lọc các đoạn không hợp lệ |
| Cấm đi ngược chiều | Mô hình đang giả định mọi kết nối hai chiều | Cạnh có hướng |
| Hạn chế số lần đổi tuyến | Kết nối giữa ga chưa thể hiện tuyến tàu đang đi | Nhãn tuyến và trạng thái tuyến hiện tại trong quá trình tìm đường |

Không phải cứ thêm nhiều dữ liệu là mô hình sẽ tốt hơn. Chỉ thêm dữ liệu giúp đáp ứng yêu cầu hoặc sửa sai các giả định. Một mô hình đường đi tối thiểu không nhất thiết phải biết biển số từng đoàn tàu.

## 4. Trừu tượng hóa xuất hiện ở nhiều tầng của khoa học máy tính

Trừu tượng hóa không chỉ nằm ở bước phân tích bài toán. Nó tạo nên những tầng làm việc từ logic đến phần cứng:

| Tầng | Điều ta làm việc trực tiếp | Những chi tiết được tạm ẩn | Khi nào phải nhìn xuống tầng thấp hơn |
| --- | --- | --- | --- |
| Bài toán và thuật toán | Đồ thị, đỉnh, cạnh, BFS | Vị trí vật lý từng ga và cách máy tính lưu dữ liệu | Khi thay đổi tiêu chí tuyến đường hoặc phát hiện đầu vào không phản ánh thực tế |
| Cấu trúc dữ liệu | Tập hợp, hàng đợi, danh sách kề | Địa chỉ ô nhớ cụ thể của từng phần tử | Khi tốc độ, bộ nhớ hoặc độ phức tạp trở thành vấn đề |
| Chương trình và API | Hàm `duong_it_chang(mang, A, F)`, kiểu đầu vào/đầu ra | Những lệnh nội bộ duyệt hàng đợi | Khi cần sửa lỗi, tối ưu hoặc thay đổi hợp đồng của hàm |
| Hệ điều hành | Mở, đọc và ghi một tệp | Cách hệ thống tệp ánh xạ nội dung lên thiết bị lưu trữ | Khi cần phân quyền, xử lý lỗi I/O hoặc bảo đảm dữ liệu được ghi bền vững |
| Mạng | Gửi yêu cầu HTTP tới một dịch vụ | Phần lớn chi tiết chuyển gói và định tuyến | Khi cần xử lý timeout, mất kết nối, xác thực hay retry |
| Cơ sở dữ liệu | Truy vấn SQL theo bảng và quan hệ | Cách công cụ cơ sở dữ liệu chọn chỉ mục, đọc trang dữ liệu | Khi cần tối ưu truy vấn, tính nhất quán giao dịch hoặc kiểm soát truy cập |

Ví dụ, khi viết `SELECT * FROM hoc_vien WHERE ma = 'HV42'`, lập trình viên mô tả **dữ liệu muốn lấy**, còn hệ quản trị cơ sở dữ liệu quyết định nhiều bước truy xuất vật lý. Tuy vậy, lập trình viên vẫn phải quan tâm đến tính đúng đắn của câu truy vấn, quyền truy cập và giao dịch khi chúng ảnh hưởng kết quả.

### Trừu tượng hóa kiểu dữ liệu và che giấu triển khai

Một **kiểu dữ liệu trừu tượng** (*abstract data type*, ADT) quy định **các phép toán và hành vi** thay vì bắt buộc một cách cài đặt duy nhất. Chẳng hạn, hàng đợi hỗ trợ:

- `enqueue(x)`: thêm phần tử vào cuối.
- `dequeue()`: lấy và loại phần tử ở đầu.
- `is_empty()`: kiểm tra hàng đợi rỗng.

Người dùng hàng đợi dựa vào quy tắc **vào trước, ra trước** (*FIFO*). Bên trong có thể dùng danh sách liên kết, mảng vòng hoặc `collections.deque`. Đây là ví dụ của **trừu tượng hóa qua giao diện**: hợp đồng hành vi ổn định giúp phần khác của chương trình không phụ thuộc quá sâu vào cách lưu trữ.

Che giấu chi tiết triển khai (*information hiding/encapsulation*) là một **cách hỗ trợ** trừu tượng hóa, nhưng không đồng nhất với nó. Một mô hình đồ thị vẫn là trừu tượng hóa ngay cả khi mọi danh sách kề đều hiển thị công khai.

### Trừu tượng hóa và độ phức tạp

Mô hình quyết định cấu trúc dữ liệu và ảnh hưởng chi phí tính toán. Với mạng có `V` ga và `E` cạnh:

- **Danh sách kề:** thường dùng `O(V + E)` bộ nhớ; thuận tiện duyệt những hàng xóm có thật, đặc biệt khi mạng thưa cạnh.
- **Ma trận kề:** dùng `O(V²)` bộ nhớ; kiểm tra trực tiếp một cặp đỉnh có cạnh hay không trong `O(1)` thời gian nếu truy cập mảng trực tiếp, nhưng tốn bộ nhớ khi mạng thưa.

Lựa chọn biểu diễn cần dựa trên câu hỏi thường xuyên phải trả lời, quy mô dữ liệu và các thao tác cần hỗ trợ. Cùng một ý tưởng «các ga có kết nối» có thể được hiện thực bằng nhiều cấu trúc, với chi phí khác nhau.

## 5. Làm sao biết mô hình giữ **đủ** thông tin?

### 5.1. Kiểm tra tính bảo toàn kết quả

Gọi `x` là tình huống thực tế, `A(x)` là mô hình trừu tượng và `f(x)` là câu trả lời đúng mà ta muốn tính. Một mô hình phù hợp phải cho phép tính câu trả lời từ chính thông tin trong mô hình, tức tồn tại cách xử lý `g` sao cho:

**`f(x) = g(A(x))`** với mọi trường hợp thuộc phạm vi đã xác định.

Hệ quả thực dụng: nếu hai tình huống `x₁` và `x₂` bị mô hình gộp thành cùng một biểu diễn, `A(x₁) = A(x₂)`, nhưng câu trả lời đúng lại khác nhau, `f(x₁) ≠ f(x₂)`, thì mô hình **không đủ thông tin**.

Ví dụ:

- Hai mạng ga giống hệt nhau về các kết nối.
- Mạng thứ nhất: A → B → F mất 10 phút; A → C → F mất 30 phút.
- Mạng thứ hai: thời gian trên hai tuyến đổi chỗ cho nhau.
- Mô hình **không trọng số** xem hai mạng là một, dù tuyến **nhanh nhất** khác nhau.

Vì vậy, muốn tối ưu thời gian thì thời gian của từng kết nối phải được giữ trong mô hình. Đây là phép thử phát hiện mất thông tin chính xác hơn việc chỉ hỏi «dữ liệu có nhiều chưa?».

### 5.2. Kiểm tra trường hợp biên và quy tắc bất biến

Một mô hình cần làm rõ:

1. **Đầu vào không hợp lệ:** ga không tồn tại, một mã đơn hàng bị thiếu, dữ liệu có giá trị không đúng kiểu.
2. **Trường hợp rỗng:** mạng không có đường đến đích; danh sách đăng ký trống.
3. **Trường hợp đặc biệt:** ga đầu trùng ga cuối; đơn hàng đã hoàn tất không được hoàn tất lần nữa.
4. **Giới hạn:** dữ liệu lớn, số lượng kết nối lớn, thay đổi liên tục.
5. **Bất biến:** những điều phải luôn đúng, ví dụ `0 ≤ so_cho_da_dang_ky ≤ suc_chua`.

Trong ví dụ BFS, hàm trả `None` nếu không có đường hoặc nếu ga đầu/cuối không thuộc dữ liệu; trả danh sách chỉ gồm ga bắt đầu khi đầu và cuối giống nhau. Các hành vi này là một phần của **hợp đồng** hàm, cần được định nghĩa chứ không suy đoán từ tên hàm.

### 5.3. Không bỏ qua quy tắc nghiệp vụ, bảo mật và thời gian

Khi đưa mô hình vào ứng dụng thật, những chi tiết tưởng là «phụ» có thể quyết định tính đúng đắn:

- **Quyền truy cập:** chỉ có mã học viên không có nghĩa người gửi yêu cầu được phép xem hồ sơ của học viên đó.
- **Thời điểm:** số chỗ trống ở phút trước không bảo đảm còn trống lúc ghi đăng ký.
- **Đơn vị đo:** số tiền 100 có thể là 100 đồng, 100 nghìn đồng hoặc 100 đơn vị tiền tệ khác; một trường dữ liệu không ghi đơn vị dễ dẫn đến sai lệch.
- **Tình trạng dữ liệu:** «chưa có giá trị», «bằng 0» và «không áp dụng» không mặc nhiên đồng nghĩa.

Trừu tượng hóa tốt thể hiện rõ **giả định và giới hạn áp dụng**. Nếu hệ thống cần xử lý nhiều yêu cầu đồng thời, mô hình đăng ký lớp học phải đi cùng quy tắc cập nhật nguyên tử/giao dịch phù hợp để không vượt sức chứa.

## 6. Phân biệt với các thao tác tư duy gần gũi

Tư duy tính toán thường sử dụng nhiều thao tác kết hợp với nhau:

| Khái niệm | Câu hỏi trọng tâm | Ví dụ với mạng ga |
| --- | --- | --- |
| **Phân rã** (*decomposition*) | Bài toán lớn gồm những phần việc nhỏ nào? | Chia thành đọc dữ liệu ga, tìm đường, hiển thị tuyến |
| **Nhận dạng mẫu** (*pattern recognition*) | Những trường hợp nào có cấu trúc tương tự? | Nhiều mạng ga đều gồm các điểm và kết nối |
| **Trừu tượng hóa** (*abstraction*) | Cần giữ gì để giải đúng câu hỏi này? | Chỉ giữ đỉnh và cạnh khi tìm đường ít chặng |
| **Khái quát hóa** (*generalization*) | Một cách giải dùng được cho nhóm bài toán nào? | Viết BFS dùng cho nhiều đồ thị không trọng số |
| **Thiết kế thuật toán** (*algorithm design*) | Các bước xử lý để tính ra kết quả là gì? | Duyệt theo chiều rộng và dựng lại đường đi |

Chúng liên hệ nhưng không thay thế nhau. Ta có thể trừu tượng hóa bài toán thành đồ thị rồi dùng thuật toán BFS; sau đó khái quát hóa hàm để xử lý bất kỳ danh sách kề hợp lệ nào.

Tương tự, **nén dữ liệu** nhằm giảm dung lượng lưu trữ hoặc truyền tải, có thể nén không mất dữ liệu; còn trừu tượng hóa nhằm giữ đặc điểm liên quan đến bài toán, có thể chủ động bỏ những chi tiết ngoài phạm vi. Hai hoạt động có mục đích khác nhau.

## 7. Ứng dụng: mô hình hóa nghiệp vụ đăng ký học phần

Một nền tảng học tập cần trả lời: **«Học viên này có đủ điều kiện đăng ký lớp này ngay lúc này không?»**. Giả sử quy tắc hiện tại là: lớp còn mở đăng ký, học viên chưa đăng ký lớp, đã hoàn thành môn tiên quyết và lớp còn chỗ.

Mô hình đầu vào có thể gồm:

| Thuộc tính | Vai trò đối với quyết định |
| --- | --- |
| `ma_hoc_vien`, `ma_lop` | Xác định đúng học viên và lớp cần xét |
| `dang_mo_dang_ky` | Kiểm tra cửa sổ đăng ký |
| `da_dang_ky` | Tránh đăng ký trùng |
| `dat_tien_quyet` | Kiểm tra điều kiện học thuật |
| `so_cho_da_dang_ky`, `suc_chua` | Kiểm tra còn chỗ |

Theo các giả định trên, điều kiện cho phép đăng ký là:

```text
du_dieu_kien =
    dang_mo_dang_ky
    AND NOT da_dang_ky
    AND dat_tien_quyet
    AND so_cho_da_dang_ky < suc_chua
```

Màu ảnh đại diện học viên, kiểu chữ trên nút «Đăng ký», hay tên hình nền không tác động đến quyết định này nên không cần nằm trong mô hình xét điều kiện. Nhưng nếu quy định được bổ sung «không được trùng lịch học», ta phải thêm **thời khóa biểu** và quy tắc kiểm tra giao nhau. Nếu triển khai nhiều người đăng ký đồng thời, bước kiểm tra và giữ chỗ phải được thiết kế bảo đảm tính nhất quán; chỉ tính biểu thức Boolean trên dữ liệu cũ chưa đủ.

Ví dụ này cho thấy trừu tượng hóa là cầu nối giữa **quy tắc đời thực** và **biểu diễn thông tin, logic, thuật toán, cơ sở dữ liệu** trong chương trình.

## 8. Tự luyện tập

**Bài tập 1 — Phân loại chi tiết.** Một ứng dụng quản lý thư viện cần trả lời «Cuốn sách có còn bản để mượn không?». Trong các yếu tố sau, yếu tố nào cần giữ: mã đầu sách, số bản hiện có thể mượn, màu bìa, vị trí nút tìm kiếm, quy tắc đặt trước, tình trạng từng bản sách?

**Gợi ý:** mã đầu sách và số bản có thể mượn là cần thiết cho câu hỏi đơn giản. Quy tắc đặt trước và tình trạng từng bản cũng cần nếu chúng ảnh hưởng quyền mượn thực tế. Màu bìa và vị trí nút thường không ảnh hưởng quyết định còn bản cho mượn.

**Bài tập 2 — Tìm thông tin bị mất.** Một chương trình chỉ lưu `{ma_don_hang, tong_tien}` để tính số tiền khách phải thanh toán. Quy định thực tế có thêm mã giảm giá, phí giao hàng và thuế. Mô hình có đủ không?

**Gợi ý:** chưa chắc. Nếu `tong_tien` đã là tổng cuối cùng được tính đúng theo các quy định, có thể đủ để hiển thị khoản phải thanh toán. Nếu `tong_tien` là tiền hàng trước giảm giá, phí vận chuyển và thuế, mô hình thiếu dữ liệu hoặc thiếu kết quả tính trung gian. Phải định nghĩa **ý nghĩa của trường** trước khi kết luận.

**Bài tập 3 — Đổi yêu cầu.** Từ chương trình tìm ga ít chặng nhất ở phần 3, hãy nêu dữ liệu và thay đổi thuật toán cần thiết để tìm đường có **tổng thời gian di chuyển nhỏ nhất**, giả sử thời gian mỗi cạnh là số không âm, cố định và đã bao gồm mọi chi phí liên quan.

**Gợi ý:** gắn thời gian làm trọng số cho cạnh và sử dụng thuật toán đường đi ngắn nhất theo tổng trọng số, ví dụ Dijkstra. BFS không còn bảo đảm tối ưu khi các cạnh có chi phí khác nhau. Nếu thời gian phụ thuộc giờ xuất phát, mô hình «trọng số cố định» lại phải được xem xét.

**Bài tập 4 — Phản ví dụ.** Hãy tự nêu hai trường hợp có cùng biểu diễn trong mô hình của bạn nhưng cần hai câu trả lời khác nhau. Xác định một thông tin phải đưa trở lại mô hình để phân biệt chúng.

## 9. Bảng kiểm trước khi chốt một mô hình

Khi biến một tình huống thành dữ liệu và chương trình, hãy tự hỏi:

1. Đề bài đã nêu rõ **đầu ra cần đúng theo tiêu chí nào** chưa?
2. Những **thuộc tính, quan hệ và quy tắc** nào có thể thay đổi câu trả lời?
3. Chi tiết nào đang bị bỏ đi, và **giả định nào** làm việc bỏ đi đó hợp lý?
4. Có **phản ví dụ** nào mà mô hình xem là giống nhau nhưng thực tế phải xử lý khác nhau không?
5. Các trường hợp biên, dữ liệu sai và giới hạn hiệu năng đã được xét chưa?
6. Nếu yêu cầu đổi, phần nào của mô hình, cấu trúc dữ liệu hoặc thuật toán phải thay đổi?

**Ghi nhớ:** trừu tượng hóa hiệu quả không có nghĩa là giữ ít thông tin nhất bằng mọi giá. Nó là việc **giữ đúng những gì đủ để giải bài toán**, trình bày rõ các giả định và sẵn sàng điều chỉnh mô hình khi mục tiêu hoặc thực tế thay đổi.
